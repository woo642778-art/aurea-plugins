// x86_64.cpp -- see x86_64.h.  Port of ../x86_min.py semantics.
#include "x86_64.h"
#include <algorithm>
#include <cmath>
#include <limits>
#include <cstdio>
#include <cstdlib>

namespace hostemu {
namespace {
constexpr uint64_t kPage = 0x1000;
int64_t sext(uint64_t v, int bits) {
    if (bits >= 64) return (int64_t)v;
    return (v >> (bits - 1)) & 1 ? (int64_t)(v - (1ull << bits)) : (int64_t)v;
}
uint64_t mask_bits(int bits) { return bits >= 64 ? ~0ull : ((1ull << bits) - 1); }
float f32_of(uint32_t b) { float f; std::memcpy(&f, &b, 4); return f; }
double f64_of(uint64_t b) { double f; std::memcpy(&f, &b, 8); return f; }
uint32_t bits_of(float f) { uint32_t b; std::memcpy(&b, &f, 4); return b; }
uint64_t bits_of(double f) { uint64_t b; std::memcpy(&b, &f, 8); return b; }
uint8_t perm_bits(const char* p) {
    uint8_t v = 0;
    for (; p && *p; ++p) v |= (*p == 'r' ? 1 : *p == 'w' ? 2 : *p == 'x' ? 4 : 0);
    return v;
}
}  // namespace

X86::X86() : X86(1ull << 20, 0x10000) {}
X86::X86(uint64_t mem_size, uint64_t la) : load_addr(la) {
    map_region(la, mem_size, "rwx");
    uint64_t rsp = la + mem_size - 0x1000;
    if (!is_mapped(rsp)) map_region(rsp & ~(kPage - 1), 0x2000, "rw");
    reg[4] = rsp;
    rip = la;
}

// ---------------- memory ----------------
void X86::map_region(uint64_t addr, uint64_t size, const char* perms) {
    if (size == 0) size = kPage;
    uint64_t first = addr & ~(kPage - 1), last = (addr + size - 1) & ~(kPage - 1);
    for (uint64_t pg = first;; pg += kPage) {
        auto& e = pages_[pg];
        e.perms = perm_bits(perms);
        if (pg == last) break;
    }
}
void X86::map_region(uint64_t addr, const uint8_t* data, size_t size,
                     const char* perms) {
    map_region(addr, size ? size : kPage, perms);
    if (size) write_raw(addr, data, size);
}
void X86::unmap_region(uint64_t addr, uint64_t size) {
    uint64_t pg = addr & ~(kPage - 1), last = (addr + size - 1) & ~(kPage - 1);
    for (;; pg += kPage) {
        auto it = pages_.find(pg);
        if (it != pages_.end()) { delete it->second.data; pages_.erase(it); }
        if (pg == fc_page_) { fc_page_ = ~0ull; fc_data_ = nullptr; }
        if (pg == last) break;
    }
}
bool X86::is_mapped(uint64_t addr, uint64_t size) const {
    uint64_t pg = addr & ~(kPage - 1);
    uint64_t last = (addr + std::max<uint64_t>(size, 1) - 1) & ~(kPage - 1);
    for (;; pg += kPage) {
        if (!pages_.count(pg)) return false;
        if (pg == last) return true;
    }
}
const X86::Page& X86::page(uint64_t va, uint8_t perm) const {
    auto it = pages_.find(va & ~(kPage - 1));
    if (it == pages_.end() || (perm && !(it->second.perms & perm)))
        throw GuestMemoryError(va, perm == 1 ? 'r' : perm == 2 ? 'w'
                                        : perm == 4 ? 'x' : 0);
    return it->second;
}
X86::Page& X86::page_mut(uint64_t va, uint8_t perm) {
    auto it = pages_.find(va & ~(kPage - 1));
    if (it == pages_.end() || (perm && !(it->second.perms & perm)))
        throw GuestMemoryError(va, perm == 1 ? 'r' : perm == 2 ? 'w'
                                        : perm == 4 ? 'x' : 0);
    return it->second;
}
void X86::read(uint64_t va, uint8_t* out, size_t size) const {
    while (size) {
        size_t n = std::min<size_t>(size, kPage - (va & (kPage - 1)));
        const Page& p = page(va, 1);
        if (p.data) std::memcpy(out, p.data->data() + (va & (kPage - 1)), n);
        else std::memset(out, 0, n);
        va += n; out += n; size -= n;
    }
}
std::vector<uint8_t> X86::read(uint64_t va, size_t size) const {
    std::vector<uint8_t> v(size);
    if (size) read(va, v.data(), size);
    return v;
}
void X86::write_raw(uint64_t va, const uint8_t* data, size_t size) {
    while (size) {
        size_t n = std::min<size_t>(size, kPage - (va & (kPage - 1)));
        Page& p = page_mut(va, 0);
        if (!p.data) {
            p.data = new std::array<uint8_t, 0x1000>();
            p.data->fill(0);
            if ((va & ~(kPage - 1)) == fc_page_) { fc_page_ = ~0ull; fc_data_ = nullptr; }
        }
        std::memcpy(p.data->data() + (va & (kPage - 1)), data, n);
        va += n; data += n; size -= n;
    }
}
void X86::write(uint64_t va, const uint8_t* data, size_t size) {
    // permission-check whole span first (Python write())
    uint64_t pg = va & ~(kPage - 1);
    uint64_t last = (va + std::max<size_t>(size, 1) - 1) & ~(kPage - 1);
    for (;; pg += kPage) { page(pg, 2); if (pg == last) break; }
    write_raw(va, data, size);
}
void X86::load(const uint8_t* code, size_t size, uint64_t addr) {
    if (!is_mapped(addr, size)) map_region(addr, size, "rwx");
    write_raw(addr, code, size);
    rip = addr;
}
uint64_t X86::read_int(uint64_t va, int size) const {
    uint8_t buf[8] = {};
    read(va, buf, size);
    uint64_t v = 0;
    for (int i = size - 1; i >= 0; --i) v = (v << 8) | buf[i];
    return v;
}
uint64_t X86::read_raw_int(uint64_t va, int size) const {
    uint64_t v = 0;
    for (int i = 0; i < size; ++i) {
        const Page& p = page(va + i, 0);
        uint8_t b = p.data ? (*p.data)[(va + i) & (kPage - 1)] : 0;
        v |= (uint64_t)b << (8 * i);
    }
    return v;
}
void X86::write_int(uint64_t va, uint64_t val, int size) {
    uint8_t buf[8] = {};
    for (int i = 0; i < size; ++i) buf[i] = (val >> (8 * i)) & 0xFF;
    write(va, buf, size);
}
void X86::write_raw_int(uint64_t va, uint64_t val, int size) {
    uint8_t buf[8] = {};
    for (int i = 0; i < size; ++i) buf[i] = (val >> (8 * i)) & 0xFF;
    write_raw(va, buf, size);
}
std::string X86::read_cstr(uint64_t va, size_t limit) const {
    std::string s;
    for (size_t i = 0; i < limit; ++i) {
        uint8_t b = (uint8_t)read_raw_int(va + i, 1);
        if (!b) break;
        s += (char)b;
    }
    return s;
}
uint8_t X86::fetch1() {
    if ((rip & ~(kPage - 1)) == fc_page_ && fc_data_)
        return fc_data_[(rip++) & (kPage - 1)];
    Page& p = page_mut(rip, 4);
    if (!p.data) { p.data = new std::array<uint8_t, 0x1000>(); p.data->fill(0); }
    fc_page_ = rip & ~(kPage - 1);
    fc_data_ = p.data->data();
    return fc_data_[(rip++) & (kPage - 1)];
}
uint64_t X86::fetch_int(int n, bool sign_extend) {
    uint64_t v = 0;
    for (int i = 0; i < n; ++i) v |= (uint64_t)fetch1() << (8 * i);
    if (sign_extend && n < 8) v = (uint64_t)sext(v, n * 8);
    return v;
}

// ---------------- regs / flags / alu ----------------
uint64_t X86::get_reg(int idx, int size, bool rex) const {
    if (size == 8) return reg[idx];
    if (size == 1 && !rex && idx >= 4 && idx <= 7)
        return (reg[idx - 4] >> 8) & 0xFF;
    return reg[idx] & mask_bits(size * 8);
}
void X86::set_reg(int idx, uint64_t val, int size, bool rex) {
    if (size == 8) reg[idx] = val;
    else if (size == 4) reg[idx] = val & 0xFFFFFFFFull;
    else if (size == 2) reg[idx] = (reg[idx] & ~0xFFFFull) | (val & 0xFFFF);
    else if (!rex && idx >= 4 && idx <= 7)
        reg[idx - 4] = (reg[idx - 4] & ~0xFF00ull) | ((val & 0xFF) << 8);
    else reg[idx] = (reg[idx] & ~0xFFull) | (val & 0xFF);
}
void X86::push(uint64_t val, int size) {
    reg[4] -= size;
    write_int(reg[4], val, size);
}
uint64_t X86::pop(int size) {
    uint64_t v = read_int(reg[4], size);
    reg[4] += size;
    return v;
}
// CET shadow stack / IBT (slice C; mirror of Python _cet_*).
// IA32_U_CET bits: 0 SH_STK_EN, 1 WR_SHSTK_EN, 2 ENDBR_EN; the
// rest are stored/read back only.  The shadow stack lives in
// ordinary guest memory at ssp (no shadow-stack page type).
// Mismatches raise Trap("cp") (#CP).
void X86::cet_call_push(uint64_t ret_addr, uint64_t) {
    if (!cet_shstk_en()) return;
    ssp -= 8;
    write_int(ssp, ret_addr, 8);
}
void X86::cet_ret_check(uint64_t target, uint64_t start) {
    if (!cet_shstk_en()) return;
    if (read_int(ssp, 8) != target) throw Trap("cp", start);
    ssp += 8;
}
void X86::cet_ibt_check(uint64_t target, uint64_t start) {
    // Indirect call/jmp landing pad: ENDBR64/32 or #CP.  Host
    // trampoline addresses are exempt (not guest code).
    if (!cet_ibt_en() || hosts_.count(target)) return;
    auto b = read(target, 4);
    bool ok = b[0] == 0xF3 && b[1] == 0x0F && b[2] == 0x1E &&
              (b[3] == 0xFA || b[3] == 0xFB);
    if (!ok) throw Trap("cp", start);
}
uint64_t X86::set_szpf(uint64_t result, int bits) {
    result &= mask_bits(bits);
    zf = result == 0;
    sf = (result >> (bits - 1)) & 1;
    pf = __builtin_parity((unsigned)(result & 0xFF)) == 0;
    return result;
}
uint64_t X86::set_flags(uint64_t result, int bits, bool c, bool o) {
    cf = c; of = o;
    return set_szpf(result, bits);
}
// op: 0 add 1 or 2 adc 3 sbb 4 and 5 sub 6 xor 7 cmp ; 8 test
uint64_t X86::alu(int op, uint64_t a, uint64_t b, int bits) {
    uint64_t mask = mask_bits(bits);
    a &= mask; b &= mask;
    int sign = bits - 1;
    if (op == 0 || op == 2) {
        __uint128_t r = (__uint128_t)a + b + (op == 2 && cf ? 1 : 0);
        af = ((a ^ b ^ (uint64_t)r) & 0x10) != 0;
        return set_flags((uint64_t)r, bits, r > mask,
                         ((~(a ^ b) & (a ^ (uint64_t)r)) >> sign) & 1);
    }
    if (op == 5 || op == 7 || op == 3) {
        __int128 r = (__int128)a - b - (op == 3 && cf ? 1 : 0);
        af = ((a ^ b ^ (uint64_t)r) & 0x10) != 0;
        return set_flags((uint64_t)r & mask, bits, r < 0,
                         (((a ^ b) & (a ^ (uint64_t)r)) >> sign) & 1);
    }
    af = false;
    if (op == 6) return set_flags(a ^ b, bits, false, false);
    if (op == 4 || op == 8) return set_flags(a & b, bits, false, false);
    return set_flags(a | b, bits, false, false);  // or
}
bool X86::cond(int cc) const {
    switch (cc) {
        case 0: return of; case 1: return !of; case 2: return cf;
        case 3: return !cf; case 4: return zf; case 5: return !zf;
        case 6: return cf || zf; case 7: return !cf && !zf;
        case 8: return sf; case 9: return !sf; case 10: return pf;
        case 11: return !pf; case 12: return sf != of;
        case 13: return sf == of; case 14: return zf || (sf != of);
        default: return !zf && (sf == of);
    }
}
uint64_t X86::flags_word() const {
    return 0x2 | cf | (pf << 2) | (af << 4) | (zf << 6) | (sf << 7) |
           (df << 10) | (of << 11);
}
void X86::set_flags_word(uint64_t v) {
    cf = v & 1; pf = v & 4; af = v & 0x10; zf = v & 0x40;
    sf = v & 0x80; df = v & 0x400; of = v & 0x800;
}
X86::Rm X86::decode_modrm(int r_bit, int x_bit, int b_bit,
                          uint64_t seg_base, bool addr32, int imm_len,
                          int imm_len_low_digit) {
    int modrm = fetch1();
    int mod = modrm >> 6, r = ((modrm >> 3) & 7) | (r_bit << 3), rm = modrm & 7;
    if (mod == 3) return {r, true, (uint64_t)(rm | (b_bit << 3))};
    uint64_t addr = 0;
    if (rm == 4) {  // SIB
        int sib = fetch1();
        int scale = sib >> 6, index = (sib >> 3) & 7, base = sib & 7;
        if (!(index == 4 && !x_bit)) addr += reg[index | (x_bit << 3)] << scale;
        if (base == 5 && mod == 0) addr += fetch_int(4, true);
        else {
            addr += reg[base | (b_bit << 3)];
            if (mod == 1) addr += fetch_int(1, true);
            else if (mod == 2) addr += fetch_int(4, true);
        }
    } else if (mod == 0 && rm == 5) {
        int64_t disp = (int64_t)fetch_int(4, true);  // fetch before reading rip (eval order!)
        int extra = imm_len_low_digit >= 0 && (r & 7) <= 1
                        ? imm_len_low_digit : imm_len;
        addr = rip + extra + disp;
    } else {
        addr = reg[rm | (b_bit << 3)];
        if (mod == 1) addr += fetch_int(1, true);
        else if (mod == 2) addr += fetch_int(4, true);
    }
    addr += seg_base;
    if (addr32) addr &= 0xFFFFFFFFull;
    return {r, false, addr};
}
uint64_t X86::rm_get(const Rm& rm, int size, bool rex) const {
    return rm.is_reg ? get_reg((int)rm.where, size, rex)
                     : read_int(rm.where, size);
}
void X86::rm_set(const Rm& rm, uint64_t val, int size, bool rex) {
    if (rm.is_reg) set_reg((int)rm.where, val, size, rex);
    else write_int(rm.where, val, size);
}

// ---------------- host trampolines ----------------
void X86::register_host(uint64_t addr, HostFn fn) { hosts_[addr] = std::move(fn); }
uint64_t X86::arg(int i) const {
    static const int kArgReg[4] = {1, 2, 8, 9};  // rcx rdx r8 r9
    if (i < 4) return reg[kArgReg[i]];
    return read_int(reg[4] + 0x28 + (i - 4) * 8, 8);
}
double X86::arg_f64(int i) const {
    if (i < 4) return f64_of(ymm[i].w[0]);
    return f64_of(read_int(reg[4] + 0x28 + (i - 4) * 8, 8));
}
float X86::arg_f32(int i) const {
    if (i < 4) return f32_of((uint32_t)ymm[i].w[0]);
    return f32_of((uint32_t)read_int(reg[4] + 0x28 + (i - 4) * 8, 8));
}
void X86::set_return_f64(double v) { ymm[0] = Vec256{}; ymm[0].w[0] = bits_of(v); }
void X86::set_return_f32(float v) { ymm[0] = Vec256{}; ymm[0].w[0] = bits_of(v); }
void X86::run_until(uint64_t halt_addr, uint64_t max_steps) {
    uint64_t n = 0;
    while (rip != halt_addr) {
        if (++n > max_steps) throw Trap("step-limit", rip);
        static const bool kTrace = std::getenv("HOSTEMU_TRACE") != nullptr;
        if (kTrace && n < 300)
            std::fprintf(stderr, "rip=%llx rax=%llx rcx=%llx rdx=%llx r8=%llx r9=%llx rsp=%llx\n",
                         (unsigned long long)rip, (unsigned long long)reg[0],
                         (unsigned long long)reg[1], (unsigned long long)reg[2],
                         (unsigned long long)reg[8], (unsigned long long)reg[9],
                         (unsigned long long)reg[4]);
        step();
    }
}

// ---------------- shifts / muldiv / strings ----------------
uint64_t X86::shift_op(int digit, uint64_t val, int count, int bits) {
    uint64_t mask = mask_bits(bits);
    val &= mask;
    if (digit <= 3) {  // rol ror rcl rcr
        if (digit >= 2) {
            count %= (bits + 1);
            __uint128_t wide = val | ((__uint128_t)(cf ? 1 : 0) << bits);
            __uint128_t wmask = bits == 64 ? (((__uint128_t)1 << 65) - 1)
                                           : (((__uint128_t)1 << (bits + 1)) - 1);
            if (count) {
                if (digit == 2)
                    wide = ((wide << count) | (wide >> (bits + 1 - count))) & wmask;
                else
                    wide = ((wide >> count) | (wide << (bits + 1 - count))) & wmask;
                cf = (wide >> bits) & 1;
            }
            uint64_t result = (uint64_t)wide & mask;
            if (count == 1) {
                bool msb = (result >> (bits - 1)) & 1;
                of = digit == 2 ? (msb ^ cf)
                                : (bits > 1 ? (msb ^ (bool)((result >> (bits - 2)) & 1)) : false);
            }
            return result;
        }
        count %= bits;
        if (!count) return val;
        uint64_t result;
        if (digit == 0) {
            result = ((val << count) | (val >> (bits - count))) & mask;
            cf = result & 1;
        } else {
            result = ((val >> count) | (val << (bits - count))) & mask;
            cf = (result >> (bits - 1)) & 1;
        }
        if (count == 1) {
            bool msb = (result >> (bits - 1)) & 1;
            of = digit == 0 ? (msb ^ cf)
                            : (bits > 1 ? (msb ^ (bool)((result >> (bits - 2)) & 1)) : false);
        }
        return result;
    }
    if (!count) return val;
    uint64_t result;
    if (digit == 4 || digit == 6) {  // shl
        cf = count <= bits ? ((val >> (bits - count)) & 1) : false;
        result = (val << count) & mask;
    } else if (digit == 5) {  // shr
        cf = count <= bits ? ((val >> (count - 1)) & 1) : false;
        result = count < bits ? (val >> count) : 0;
    } else {  // sar
        int64_t sval = sext(val, bits);
        cf = (sval >> (count - 1)) & 1;
        result = count < bits ? (uint64_t)(sval >> count) & mask
                              : (sval < 0 ? mask : 0);
    }
    set_szpf(result, bits);
    if (count == 1) {
        if (digit == 4 || digit == 6) of = ((result >> (bits - 1)) & 1) ^ cf;
        else if (digit == 5) of = (val >> (bits - 1)) & 1;
        else of = false;
    }
    return result;
}
void X86::muldiv(int digit, uint64_t src, int size, uint64_t start) {
    int bits = size * 8;
    uint64_t mask = mask_bits(bits);
    src &= mask;
    if (size == 1) {
        uint64_t a = reg[0] & 0xFF;
        if (digit == 4) {
            uint64_t r = a * src;
            set_reg(0, r, 2, false); cf = of = r > 0xFF;
        } else if (digit == 5) {
            int64_t r = sext(a, 8) * sext(src, 8);
            set_reg(0, (uint64_t)r & 0xFFFF, 2, false);
            cf = of = !(r >= -128 && r <= 127);
        } else if (digit == 6) {
            if (!src) throw Trap("divide-error", start);
            uint64_t dvd = reg[0] & 0xFFFF, q = dvd / src, rem = dvd % src;
            if (q > 0xFF) throw Trap("divide-error", start);
            set_reg(0, (rem << 8) | q, 2, false);
        } else {
            if (!src) throw Trap("divide-error", start);
            int64_t dvd = sext(reg[0] & 0xFFFF, 16), dvs = sext(src, 8);
            int64_t q = dvd / dvs, rem = dvd - q * dvs;
            if (q < -128 || q > 127) throw Trap("divide-error", start);
            set_reg(0, ((uint64_t)(rem & 0xFF) << 8) | (uint64_t)(q & 0xFF), 2, false);
        }
        return;
    }
    uint64_t lo = get_reg(0, size, false), hi = get_reg(2, size, false);
    if (digit == 4) {
        __uint128_t r = (__uint128_t)lo * src;
        set_reg(0, (uint64_t)r & mask, size, false);
        set_reg(2, (uint64_t)(r >> bits) & mask, size, false);
        cf = of = (r >> bits) != 0;
    } else if (digit == 5) {
        __int128 r = (__int128)sext(lo, bits) * sext(src, bits);
        set_reg(0, (uint64_t)r & mask, size, false);
        set_reg(2, (uint64_t)(r >> bits) & mask, size, false);
        cf = of = !(r >= -((__int128)1 << (bits - 1)) && r < ((__int128)1 << (bits - 1)));
    } else if (digit == 6) {
        if (!src) throw Trap("divide-error", start);
        __uint128_t dvd = ((__uint128_t)hi << bits) | lo;
        __uint128_t q = dvd / src;
        if (q > mask) throw Trap("divide-error", start);
        set_reg(0, (uint64_t)q, size, false);
        set_reg(2, (uint64_t)(dvd % src), size, false);
    } else {
        if (!src) throw Trap("divide-error", start);
        __uint128_t raw = ((__uint128_t)hi << bits) | lo;
        __int128 dvd;
        if (bits == 64) dvd = (__int128)(int64_t)hi * ((__int128)1 << 64) + lo;
        else dvd = (raw >> (2 * bits - 1)) & 1
                  ? (__int128)raw - ((__int128)1 << (2 * bits))
                  : (__int128)raw;
        __int128 dvs = sext(src, bits);
        __int128 q = dvd / dvs, rem = dvd - q * dvs;
        if (q < -((__int128)1 << (bits - 1)) || q >= ((__int128)1 << (bits - 1)))
            throw Trap("divide-error", start);
        set_reg(0, (uint64_t)q & mask, size, false);
        set_reg(2, (uint64_t)rem & mask, size, false);
    }
}
void X86::string_op(int op, int size, int rep, bool /*addr32*/) {
    int64_t stepv = df ? -size : size;
    if (rep && reg[1] == 0) return;
    if (rep && (op == 0xA4 || op == 0xA5) && !df) {
        uint64_t total = reg[1] * (uint64_t)size, src = reg[6], dst = reg[7];
        if (!(src < dst && dst < src + total)) {
            write(dst, read(src, total).data(), total);
            reg[6] = src + total; reg[7] = dst + total; reg[1] = 0;
            return;
        }
    }
    if (rep && (op == 0xAA || op == 0xAB)) {
        uint64_t total = reg[1] * (uint64_t)size, dst = reg[7];
        std::vector<uint8_t> pat(total);
        for (uint64_t i = 0; i < reg[1]; ++i)
            for (int j = 0; j < size; ++j)
                pat[i * size + j] = (reg[0] >> (8 * j)) & 0xFF;
        if (df) { write(dst - total + size, pat.data(), total); reg[7] = dst - total; }
        else { write(dst, pat.data(), total); reg[7] = dst + total; }
        reg[1] = 0;
        return;
    }
    while (true) {
        if (rep) {
            if (reg[1] == 0) break;
            reg[1]--;
        }
        if (op == 0xA4 || op == 0xA5) {
            write_int(reg[7], read_int(reg[6], size), size);
            reg[6] += stepv; reg[7] += stepv;
        } else if (op == 0xA6 || op == 0xA7) {
            alu(7, read_int(reg[6], size), read_int(reg[7], size), size * 8);
            reg[6] += stepv; reg[7] += stepv;
        } else if (op == 0xAA || op == 0xAB) {
            write_int(reg[7], reg[0], size);
            reg[7] += stepv;
        } else if (op == 0xAC || op == 0xAD) {
            set_reg(0, read_int(reg[6], size), size, false);
            reg[6] += stepv;
        } else {
            alu(7, get_reg(0, size, false), read_int(reg[7], size), size * 8);
            reg[7] += stepv;
        }
        if (!rep) break;
        if (op == 0xA6 || op == 0xA7 || op == 0xAE || op == 0xAF) {
            if (rep == 0xF3 && !zf) break;
            if (rep == 0xF2 && zf) break;
        }
    }
}
// ---- main step: prefixes + integer core (mirrors x86_min.step) ----
void X86::step() {
    auto hit = hosts_.find(rip);
    if (hit != hosts_.end()) {
        executed++;
        bool has_ret = false;
        int64_t ret = hit->second(*this, has_ret);
        if (has_ret) reg[0] = (uint64_t)ret;
        rip = pop();
        cet_ret_check(rip, rip);
        return;
    }
    uint64_t start = rip;
    int prefix = 0, rep = 0, rex = 0;
    bool op66 = false, addr32 = false, rex_present = false;
    uint64_t seg_base = 0;
    int op;
    while (true) {
        op = fetch1();
        if (op == 0x66) { op66 = true; prefix = 0x66; }
        else if (op == 0x67) addr32 = true;
        else if (op == 0xF2 || op == 0xF3) { rep = op; prefix = op; }
        else if (op == 0xF0) {}
        else if (op == 0x64) seg_base = fs_base;
        else if (op == 0x65) seg_base = gs_base;
        else if (op == 0x2E || op == 0x36 || op == 0x3E || op == 0x26) seg_base = 0;
        else if (op >= 0x40 && op <= 0x4F) { rex = op & 0xF; rex_present = true; }
        else break;
    }
    executed++;
    int r_bit = (rex >> 2) & 1, x_bit = (rex >> 1) & 1, b_bit = rex & 1;
    int opsize = (rex & 8) ? 8 : (op66 ? 2 : 4);
    int bits = opsize * 8;
    auto decode = [&]() {
        // Immediate length after ModRM (RIP-relative base is the end
        // of the instruction; mirrors x86_min.step's decode()).
        int imm_len = 0, imm_len_low = -1;
        if (op == 0x80 || op == 0x82 || op == 0x83 || op == 0xC0 ||
            op == 0xC1 || op == 0xC6 || op == 0x6B)
            imm_len = 1;
        else if (op == 0x81 || op == 0xC7 || op == 0x69)
            imm_len = opsize == 2 ? 2 : 4;
        else if (op == 0xF6)
            imm_len_low = 1;
        else if (op == 0xF7)
            imm_len_low = opsize == 2 ? 2 : 4;
        return decode_modrm(r_bit, x_bit, b_bit, seg_base, addr32,
                            imm_len, imm_len_low);
    };

    if ((op == 0xC4 || op == 0xC5) && !rex_present && !op66 && !rep) {
        exec_vex(op, start, seg_base, addr32);
        return;
    }
    if (op == 0x62 && !rex_present && !op66 && !rep) {
        exec_evex(start, seg_base, addr32);
        return;
    }
    if (op == 0x62) throw UnsupportedOpcode(op, start, "EVEX/AVX-512 prefixed");
    if (op < 0x40 && (op & 7) <= 5) {  // ALU forms
        int name = op >> 3, form = op & 7;
        if (form <= 3) {
            int size = (form == 0 || form == 2) ? 1 : opsize;
            Rm rm = decode();
            if (form <= 1) {
                uint64_t r = alu(name, rm_get(rm, size, rex_present),
                                 get_reg(rm.reg, size, rex_present), size * 8);
                if (name != 7) rm_set(rm, r, size, rex_present);
            } else {
                uint64_t r = alu(name, get_reg(rm.reg, size, rex_present),
                                 rm_get(rm, size, rex_present), size * 8);
                if (name != 7) set_reg(rm.reg, r, size, rex_present);
            }
        } else {
            int size = form == 4 ? 1 : opsize;
            uint64_t imm = fetch_int(size == 1 ? 1 : (size == 2 ? 2 : 4), true);
            uint64_t r = alu(name, get_reg(0, size, false), imm, size * 8);
            if (name != 7) set_reg(0, r, size, false);
        }
        return;
    }
    if (op == 0x80 || op == 0x81 || op == 0x83) {
        int size = op == 0x80 ? 1 : opsize;
        Rm rm = decode();
        int name = rm.reg & 7;
        uint64_t imm = op == 0x83 ? fetch_int(1, true)
                       : op == 0x80 ? fetch_int(1)
                                    : fetch_int(size == 2 ? 2 : 4, true);
        uint64_t r = alu(name, rm_get(rm, size, rex_present), imm, size * 8);
        if (name != 7) rm_set(rm, r, size, rex_present);
        return;
    }
    if (op == 0x84 || op == 0x85) {
        int size = op == 0x84 ? 1 : opsize;
        Rm rm = decode();
        alu(8, rm_get(rm, size, rex_present), get_reg(rm.reg, size, rex_present), size * 8);
        return;
    }
    if (op == 0xA8 || op == 0xA9) {
        int size = op == 0xA8 ? 1 : opsize;
        uint64_t imm = fetch_int(size == 1 ? 1 : (size == 2 ? 2 : 4));
        alu(8, get_reg(0, size, false), imm, size * 8);
        return;
    }
    if (op == 0x86 || op == 0x87) {
        int size = op == 0x86 ? 1 : opsize;
        Rm rm = decode();
        uint64_t a = rm_get(rm, size, rex_present), b = get_reg(rm.reg, size, rex_present);
        rm_set(rm, b, size, rex_present);
        set_reg(rm.reg, a, size, rex_present);
        return;
    }
    if (op >= 0x91 && op <= 0x97) {
        int idx = (op - 0x90) | (b_bit << 3);
        uint64_t a = get_reg(0, opsize, false), b = get_reg(idx, opsize, false);
        set_reg(0, b, opsize, false); set_reg(idx, a, opsize, false);
        return;
    }
    if (op >= 0x88 && op <= 0x8B) {
        int size = (op == 0x88 || op == 0x8A) ? 1 : opsize;
        Rm rm = decode();
        if (op == 0x88 || op == 0x89) rm_set(rm, get_reg(rm.reg, size, rex_present), size, rex_present);
        else set_reg(rm.reg, rm_get(rm, size, rex_present), size, rex_present);
        return;
    }
    if (op == 0x8C) { Rm rm = decode(); rm_set(rm, 0, opsize == 8 ? 8 : 2, rex_present); return; }
    if (op == 0x8E) { decode(); return; }
    if (op == 0x8D) {
        Rm rm = decode();
        if (rm.is_reg) throw UnsupportedOpcode(op, start, "lea mod=3");
        set_reg(rm.reg, rm.where, opsize, rex_present);
        return;
    }
    if (op == 0x8F) {
        Rm rm = decode();
        if (rm.reg & 7) throw UnsupportedOpcode(op, start, "8F /digit");
        int size = op66 ? 2 : 8;
        rm_set(rm, pop(size), size, rex_present);
        return;
    }
    if (op == 0xC6 || op == 0xC7) {
        int size = op == 0xC6 ? 1 : opsize;
        Rm rm = decode();
        if (rm.reg & 7) throw UnsupportedOpcode(op, start, "C6/C7 /digit");
        uint64_t imm = fetch_int(size == 1 ? 1 : (size == 2 ? 2 : 4), true);
        rm_set(rm, imm, size, rex_present);
        return;
    }
    if (op >= 0xB0 && op <= 0xB7) {
        set_reg((op - 0xB0) | (b_bit << 3), fetch1(), 1, rex_present);
        return;
    }
    if (op >= 0xB8 && op <= 0xBF) {
        set_reg((op - 0xB8) | (b_bit << 3), fetch_int(opsize), opsize, false);
        return;
    }
    if (op >= 0xA0 && op <= 0xA3) {
        int size = (op == 0xA0 || op == 0xA2) ? 1 : opsize;
        uint64_t addr = fetch_int(addr32 ? 4 : 8) + seg_base;
        if (op == 0xA0 || op == 0xA1) set_reg(0, read_int(addr, size), size, false);
        else write_int(addr, get_reg(0, size, false), size);
        return;
    }
    if (op == 0x63) {
        Rm rm = decode();
        int src_size = op66 ? 2 : 4;
        uint64_t v = (uint64_t)sext(rm_get(rm, src_size, rex_present), src_size * 8);
        set_reg(rm.reg, v, (rex & 8) ? 8 : 4, rex_present);
        return;
    }
    if (op == 0x69 || op == 0x6B) {
        Rm rm = decode();
        int immn = opsize == 2 ? (op == 0x69 ? 2 : 1) : (op == 0x69 ? 4 : 1);
        int64_t imm = (int64_t)fetch_int(immn, true);
        __int128 r = (__int128)sext(rm_get(rm, opsize, rex_present), bits) * imm;
        set_reg(rm.reg, (uint64_t)r, opsize, rex_present);
        cf = of = !(r >= -((__int128)1 << (bits - 1)) && r < ((__int128)1 << (bits - 1)));
        set_szpf((uint64_t)r, bits);
        return;
    }
    if (op >= 0x50 && op <= 0x57) { push(reg[(op - 0x50) | (b_bit << 3)], op66 ? 2 : 8); return; }
    if (op >= 0x58 && op <= 0x5F) {
        int idx = (op - 0x58) | (b_bit << 3);
        uint64_t v = pop(op66 ? 2 : 8);
        if (op66) set_reg(idx, v, 2, false); else reg[idx] = v;
        return;
    }
    if (op == 0x68) { push(fetch_int(4, true), op66 ? 2 : 8); return; }
    if (op == 0x6A) { push(fetch_int(1, true), op66 ? 2 : 8); return; }
    if (op == 0x9C) { push(flags_word(), op66 ? 2 : 8); return; }
    if (op == 0x9D) { set_flags_word(pop(op66 ? 2 : 8)); return; }
    if (op == 0x9E) {
        uint64_t ah = (reg[0] >> 8) & 0xFF;
        sf = ah & 0x80; zf = ah & 0x40; af = ah & 0x10; pf = ah & 4; cf = ah & 1;
        return;
    }
    if (op == 0x9F) {
        uint64_t v = (sf << 7) | (zf << 6) | (af << 4) | (pf << 2) | 2 | cf;
        reg[0] = (reg[0] & ~0xFF00ull) | (v << 8);
        return;
    }
    if (op == 0xC8) {
        uint64_t frame = fetch_int(2);
        int level = fetch1() & 31;
        push(reg[5]);
        uint64_t frame_ptr = reg[4];
        for (int i = 1; i < level; ++i) { reg[5] -= 8; push(read_int(reg[5], 8)); }
        if (level) push(frame_ptr);
        reg[5] = frame_ptr;
        reg[4] -= frame;
        return;
    }
    if (op == 0xC9) { reg[4] = reg[5]; reg[5] = pop(); return; }
    if (op == 0xE8) {
        int64_t rel = (int64_t)fetch_int(4, true);
        cet_call_push(rip, start);
        push(rip); rip += rel; return;
    }
    if (op == 0xC2 || op == 0xC3) {
        uint64_t imm = op == 0xC2 ? fetch_int(2) : 0;
        rip = pop();
        cet_ret_check(rip, start);
        reg[4] += imm;
        return;
    }
    if (op == 0xE9 || op == 0xEB) { int64_t rel = (int64_t)fetch_int(op == 0xE9 ? 4 : 1, true); rip += rel; return; }
    if (op >= 0x70 && op <= 0x7F) {
        int64_t rel = (int64_t)fetch_int(1, true);
        if (cond(op & 0xF)) rip += rel;
        return;
    }
    if (op >= 0xE0 && op <= 0xE3) {
        int64_t rel = (int64_t)fetch_int(1, true);
        bool take;
        if (op == 0xE3) take = (reg[1] & (addr32 ? 0xFFFFFFFFull : ~0ull)) == 0;
        else {
            reg[1] = addr32 ? (reg[1] - 1) & 0xFFFFFFFFull : reg[1] - 1;
            take = reg[1] != 0 && (op == 0xE2 || (op == 0xE1 && zf) || (op == 0xE0 && !zf));
        }
        if (take) rip += rel;
        return;
    }
    if (op == 0xC0 || op == 0xC1 || op == 0xD0 || op == 0xD1 || op == 0xD2 || op == 0xD3) {
        int size = (op == 0xC0 || op == 0xD0 || op == 0xD2) ? 1 : opsize;
        Rm rm = decode();
        int count = (op == 0xC0 || op == 0xC1) ? fetch1()
                    : (op == 0xD2 || op == 0xD3) ? (int)(reg[1] & 0xFF) : 1;
        count &= size == 8 ? 63 : 31;
        rm_set(rm, shift_op(rm.reg & 7, rm_get(rm, size, rex_present), count, size * 8),
               size, rex_present);
        return;
    }
    if (op == 0xF6 || op == 0xF7) {
        int size = op == 0xF6 ? 1 : opsize;
        Rm rm = decode();
        int digit = rm.reg & 7;
        if (digit <= 1) {
            uint64_t imm = fetch_int(size == 1 ? 1 : (size == 2 ? 2 : 4));
            alu(8, rm_get(rm, size, rex_present), imm, size * 8);
        } else if (digit == 2) {
            rm_set(rm, ~rm_get(rm, size, rex_present), size, rex_present);
        } else if (digit == 3) {
            uint64_t v = rm_get(rm, size, rex_present);
            rm_set(rm, alu(5, 0, v, size * 8), size, rex_present);
        } else {
            muldiv(digit, rm_get(rm, size, rex_present), size, start);
        }
        return;
    }
    if (op == 0xFE || op == 0xFF) {
        int size = op == 0xFE ? 1 : opsize;
        Rm rm = decode();
        int digit = rm.reg & 7;
        if (digit <= 1) {
            bool saved_cf = cf;
            uint64_t r = alu(digit == 0 ? 0 : 5, rm_get(rm, size, rex_present), 1, size * 8);
            cf = saved_cf;
            rm_set(rm, r, size, rex_present);
        } else if (op == 0xFF && digit == 2) {
            uint64_t target = rm_get(rm, 8, rex_present);
            cet_ibt_check(target, start);
            cet_call_push(rip, start);
            push(rip); rip = target;
        } else if (op == 0xFF && digit == 4) {
            uint64_t target = rm_get(rm, 8, rex_present);
            cet_ibt_check(target, start);
            rip = target;
        } else if (op == 0xFF && digit == 6) {
            push(rm_get(rm, op66 ? 2 : 8, rex_present), op66 ? 2 : 8);
        } else throw UnsupportedOpcode(op, start, "FE/FF far");
        return;
    }
    if (op == 0x90) return;  // nop / pause
    if (op == 0x98) {
        if (opsize == 2) set_reg(0, (uint64_t)sext(reg[0] & 0xFF, 8), 2, false);
        else if (opsize == 4) set_reg(0, (uint64_t)sext(reg[0] & 0xFFFF, 16), 4, false);
        else reg[0] = (uint64_t)sext(reg[0] & 0xFFFFFFFFull, 32);
        return;
    }
    if (op == 0x99) {
        if (opsize == 2) set_reg(2, sext(reg[0] & 0xFFFF, 16) < 0 ? 0xFFFF : 0, 2, false);
        else if (opsize == 4) set_reg(2, sext(reg[0] & 0xFFFFFFFFull, 32) < 0 ? 0xFFFFFFFFull : 0, 4, false);
        else reg[2] = (int64_t)reg[0] < 0 ? ~0ull : 0;
        return;
    }
    if (op >= 0xA4 && op <= 0xAF && op != 0xA8 && op != 0xA9) {
        int size = (op == 0xA4 || op == 0xA6 || op == 0xAA || op == 0xAC || op == 0xAE) ? 1 : opsize;
        string_op(op, size, rep, addr32);
        return;
    }
    if (op == 0xD7) { set_reg(0, read_int(reg[3] + (reg[0] & 0xFF), 1), 1, false); return; }
    if (op == 0xF4) throw Trap("hlt", start);
    if (op == 0xF5) { cf = !cf; return; }
    if (op == 0xF8) { cf = false; return; }
    if (op == 0xF9) { cf = true; return; }
    if (op == 0xFA || op == 0xFB || op == 0x9B) return;
    if (op == 0xFC) { df = false; return; }
    if (op == 0xFD) { df = true; return; }
    if (op == 0xCC) throw Trap("int3", start);
    if (op == 0xCD) throw Trap("int " + std::to_string(fetch1()), start);
    if (op == 0xF1) throw Trap("int1", start);
    if (op >= 0xD8 && op <= 0xDF) { exec_x87(op, rex, rex_present, seg_base, addr32, start); return; }
    if (op == 0x0F) {
        int op2 = fetch1();
        exec_0f(op2, prefix, op66, rex, rex_present, seg_base, addr32, start);
        return;
    }
    throw UnsupportedOpcode(op, start);
}
// XSAVE state components beyond the legacy area, in XCR0 bit
// order: (bit, size, standard offset).  AVX = ymm upper halves,
// opmask = k0-7, ZMM_Hi256 = zmm0-15 bits 256-511, Hi16_ZMM =
// zmm16-31, XTILECFG/XTILEDATA = AMX config / tmm0-7.  The tile
// offsets sit right after Hi16_ZMM (no PKRU/CET/HDC components
// here), so the full standard area is 10688 bytes; CPUID leaf D
// reports exactly this layout.  Mirror of _XSAVE_COMPONENTS.
namespace {
const struct { uint64_t bit; int size; int off; } kXsaveComponents[] = {
    {0x04, 256, 576}, {0x20, 64, 832}, {0x40, 512, 896},
    {0x80, 1024, 1408}, {1ull << 17, 64, 2432},
    {1ull << 18, 8192, 2496}};
constexpr uint64_t kXcr0Valid = 0x600E7;
constexpr int kXsaveSize = 10688;
}  // namespace
std::vector<uint8_t> X86::xsave_area(uint64_t mask, bool compacted) {
    sync_zmm_in();
    mask &= kXcr0Valid;
    // A tile component whose IA32_XFD bit is set saves as its
    // init state: zero bytes, clear in XSTATE_BV (compacted slot
    // still present via XCOMP_BV).
    uint64_t bv = mask & ~xfd;
    std::vector<uint8_t> area(kXsaveSize, 0);
    if (mask & 1) {
        std::memcpy(area.data(), &fpu_cw, 2);
        std::memcpy(area.data() + 2, &fpu_sw, 2);
    }
    // MXCSR is part of the SSE component in the compacted format;
    // the standard format always writes it (existing behaviour).
    if (!compacted || (mask & 2))
        std::memcpy(area.data() + 24, &mxcsr, 4);
    if (mask & 2)
        for (int i = 0; i < 16; ++i)
            std::memcpy(area.data() + 160 + i * 16, ymm[i].w, 16);
    std::memcpy(area.data() + 512, &bv, 8);  // XSTATE_BV
    uint64_t xcomp = compacted ? (mask | (1ull << 63)) : 0;
    std::memcpy(area.data() + 520, &xcomp, 8);  // XCOMP_BV
    int packed = 576;
    for (const auto& comp : kXsaveComponents) {
        if (!(mask & comp.bit)) continue;
        if (!(bv & comp.bit)) {  // XFD-disabled: slot stays zero
            packed = (compacted ? packed : comp.off) + comp.size;
            continue;
        }
        int off = compacted ? packed : comp.off;
        uint8_t* dst = area.data() + off;
        if (comp.bit == 0x04)
            for (int i = 0; i < 16; ++i)
                std::memcpy(dst + i * 16,
                            reinterpret_cast<const uint8_t*>(ymm[i].w) + 16,
                            16);
        else if (comp.bit == 0x20)
            for (int i = 0; i < 8; ++i)
                std::memcpy(dst + i * 8, &k[i], 8);
        else if (comp.bit == 0x40)
            for (int i = 0; i < 16; ++i)
                std::memcpy(dst + i * 32,
                            reinterpret_cast<const uint8_t*>(zmm[i].w) + 32,
                            32);
        else if (comp.bit == 0x80)
            for (int i = 0; i < 16; ++i)
                std::memcpy(dst + i * 64, zmm[16 + i].w, 64);
        else if (comp.bit == (1ull << 17)) {
            auto cfg = tile_cfg_bytes();
            std::memcpy(dst, cfg.data(), 64);
        } else
            std::memcpy(dst, tmm, 8192);
        packed = off + comp.size;
    }
    sync_zmm_out();
    if (compacted) area.resize(std::max(576, packed));
    return area;
}
void X86::xrstor_from(uint64_t addr, uint64_t mask,
                      bool require_compacted, uint64_t start) {
    mask &= kXcr0Valid;
    auto head = read(addr, 576);
    uint64_t bv, xcomp;
    std::memcpy(&bv, head.data() + 512, 8);
    std::memcpy(&xcomp, head.data() + 520, 8);
    bv &= kXcr0Valid;
    bool compacted = (xcomp >> 63) != 0;
    if (require_compacted && !compacted) throw Trap("gp", start);
    // Component offsets: standard slots, or packed from 576 in
    // bit order for the components XCOMP_BV says are present.  A
    // requested component with no slot (or BV clear) initializes.
    int offsets[6];
    int packed = 576, span_end = 576;
    for (int i = 0; i < 6; ++i) {
        const auto& comp = kXsaveComponents[i];
        if (compacted) {
            if (xcomp & comp.bit) {
                offsets[i] = packed;
                packed += comp.size;
                span_end = packed;
            } else offsets[i] = -1;
        } else {
            offsets[i] = comp.off;
            span_end = std::max(span_end, comp.off + comp.size);
        }
    }
    std::vector<uint8_t> area(kXsaveSize, 0);
    std::memcpy(area.data(), head.data(), 576);
    if (span_end > 576) {
        auto ext = read(addr + 576, span_end - 576);
        std::memcpy(area.data() + 576, ext.data(), ext.size());
    }
    auto comp_ptr = [&](uint64_t bit) -> const uint8_t* {
        for (int i = 0; i < 6; ++i)
            if (kXsaveComponents[i].bit == bit && (bv & bit) &&
                offsets[i] >= 0)
                return area.data() + offsets[i];
        return nullptr;
    };
    // An invalid XTILECFG faults (#GP) before any component is
    // restored, as LDTILECFG would reject it.
    bool have_tile_cfg = (mask & (1ull << 17)) != 0;
    int cfg_palette = 0, cfg_start = 0, cfg_rows[8] = {},
        cfg_colsb[8] = {};
    if (have_tile_cfg) {
        const uint8_t* src = comp_ptr(1ull << 17);
        if (src)
            tile_cfg_parse(src, start, cfg_palette, cfg_start,
                           cfg_rows, cfg_colsb);
    }
    if (mask & 1) {
        if (bv & 1) {
            std::memcpy(&fpu_cw, area.data(), 2);
            std::memcpy(&fpu_sw, area.data() + 2, 2);
        } else {
            fpu_cw = 0x037F;
            fpu_sw = 0;
        }
    }
    // MXCSR loads with SSE, or with AVX in the standard format.
    if ((mask & 2) || (!compacted && (mask & 4)))
        mxcsr = (bv & 2) ? [&] {
            uint32_t v;
            std::memcpy(&v, area.data() + 24, 4);
            return v;
        }()
                         : 0x1F80;
    if (mask & 2)
        for (int i = 0; i < 16; ++i) {
            uint8_t* dst = reinterpret_cast<uint8_t*>(ymm[i].w);
            if (bv & 2)
                std::memcpy(dst, area.data() + 160 + i * 16, 16);
            else
                std::memset(dst, 0, 16);
            std::memcpy(zmm[i].w, dst, 16);
        }
    if (mask & 4) {
        const uint8_t* src = comp_ptr(0x04);
        for (int i = 0; i < 16; ++i) {
            uint8_t* dst = reinterpret_cast<uint8_t*>(ymm[i].w) + 16;
            if (src) std::memcpy(dst, src + i * 16, 16);
            else std::memset(dst, 0, 16);
            std::memcpy(reinterpret_cast<uint8_t*>(zmm[i].w) + 16, dst,
                        16);
        }
    }
    if (mask & 0x20) {
        const uint8_t* src = comp_ptr(0x20);
        for (int i = 0; i < 8; ++i)
            if (src) std::memcpy(&k[i], src + i * 8, 8);
            else k[i] = 0;
    }
    if (mask & 0x40) {
        const uint8_t* src = comp_ptr(0x40);
        for (int i = 0; i < 16; ++i) {
            uint8_t* dst = reinterpret_cast<uint8_t*>(zmm[i].w) + 32;
            if (src) std::memcpy(dst, src + i * 32, 32);
            else std::memset(dst, 0, 32);
        }
    }
    if (mask & 0x80) {
        const uint8_t* src = comp_ptr(0x80);
        for (int i = 0; i < 16; ++i)
            if (src) std::memcpy(zmm[16 + i].w, src + i * 64, 64);
            else zmm[16 + i] = Vec512{};
    }
    if (have_tile_cfg) {
        tile_palette = cfg_palette;
        tile_start_row = cfg_start;
        std::memcpy(tile_rows, cfg_rows, sizeof(tile_rows));
        std::memcpy(tile_colsb, cfg_colsb, sizeof(tile_colsb));
        if (tile_palette == 0) std::memset(tmm, 0, sizeof(tmm));
    }
    if (mask & (1ull << 18)) {
        const uint8_t* src = comp_ptr(1ull << 18);
        if (src) std::memcpy(tmm, src, 8192);
        else std::memset(tmm, 0, sizeof(tmm));
    }
}

// ---- 0F escape: integer ops + SSE dispatch ----
void X86::exec_0f(int op2, int prefix, bool op66, int rex, bool rex_present,
                  uint64_t seg_base, bool addr32, uint64_t start) {
    int r_bit = (rex >> 2) & 1, x_bit = (rex >> 1) & 1, b_bit = rex & 1;
    int opsize = (rex & 8) ? 8 : (op66 ? 2 : 4);
    auto decode = [&]() {
        int imm_len = (op2 == 0x70 || op2 == 0x71 || op2 == 0x72 ||
                       op2 == 0x73 || op2 == 0xA4 || op2 == 0xAC ||
                       op2 == 0xBA || op2 == 0xC2 || op2 == 0xC4 ||
                       op2 == 0xC5 || op2 == 0xC6)
                          ? 1 : 0;
        return decode_modrm(r_bit, x_bit, b_bit, seg_base, addr32,
                            imm_len);
    };
    if (op2 == 0x38 || op2 == 0x3A) {
        int op3 = fetch1();
        if (op2 == 0x38 && (op3 == 0xF0 || op3 == 0xF1)) {
            if (prefix == 0xF2) {  // crc32 (CRC32C)
                int src_size = op3 == 0xF0 ? 1 : (op66 ? 2 : ((rex & 8) ? 8 : 4));
                Rm rm = decode();
                uint64_t src = rm_get(rm, src_size, rex_present);
                uint32_t crc = (uint32_t)get_reg(rm.reg, 4, rex_present);
                for (int i = 0; i < src_size; ++i) {
                    crc ^= (src >> (8 * i)) & 0xFF;
                    for (int k = 0; k < 8; ++k)
                        crc = (crc >> 1) ^ (0x82F63B78u & (uint32_t)-(int32_t)(crc & 1));
                }
                set_reg(rm.reg, crc, (rex & 8) ? 8 : 4, rex_present);
                return;
            }
            int size = opsize;  // movbe
            Rm rm = decode();
            auto bswap = [](uint64_t v, int n) {
                uint64_t r = 0;
                for (int i = 0; i < n; ++i) r = (r << 8) | ((v >> (8 * i)) & 0xFF);
                return r;
            };
            if (op3 == 0xF0) set_reg(rm.reg, bswap(rm_get(rm, size, rex_present), size), size, rex_present);
            else rm_set(rm, bswap(get_reg(rm.reg, size, rex_present), size), size, rex_present);
            return;
        }
        if (op2 == 0x38 && (op3 == 0xF8 || op3 == 0xF9)) {
            // MOVDIRI (F9, store reg -> mem), MOVDIR64B (66 F8),
            // ENQCMD (F2 F8) / ENQCMDS (F3 F8): 64-byte copy from
            // mem to the address in the reg operand.  ENQCMD
            // reports success in ZF (modelled queue never full).
            Rm rm = decode();
            if (op3 == 0xF9) {
                if (rm.is_reg || prefix != 0)
                    throw UnsupportedOpcode(op3, start, "0F 38 F9");
                write_int(rm.where, get_reg(rm.reg, opsize, rex_present),
                          opsize);
                return;
            }
            if (rm.is_reg || prefix == 0)
                throw UnsupportedOpcode(op3, start, "0F 38 F8");
            auto data = read(rm.where, 64);
            write(get_reg(rm.reg, 8, rex_present), data.data(), 64);
            if (prefix != 0x66) zf = false;  // ENQCMD success
            return;
        }
        if (op2 == 0x38 && (op3 == 0xF5 || op3 == 0xF6) &&
            prefix == 0x66 && (read(rip, 1)[0] >> 6) != 3) {
            // WRUSS (F5) / WRSS (F6) m, r (memory form only; the
            // reg form is ADCX).  WR_SHSTK_EN gates it (U_CET
            // for WRUSS, S_CET for WRSS), else #GP.
            Rm rm = decode();
            uint64_t gate = op3 == 0xF5 ? cet_u : cet_s;
            if (!(gate & 2)) throw Trap("gp", start);
            int size = (rex & 8) ? 8 : 4;
            write_int(rm.where, get_reg(rm.reg, size, rex_present),
                      size);
            return;
        }
        VecCtx c; c.prefix = prefix; c.rex = rex; c.rex_present = rex_present;
        c.seg_base = seg_base; c.addr32 = addr32; c.start = start;
        c.map = op2;
        bool ok = op2 == 0x38 ? exec_sse_0f38(op3, c) : exec_sse_0f3a(op3, c);
        if (ok) return;
        throw UnsupportedOpcode(op3, start, "0F 38/3A");
    }
    if (op2 >= 0x80 && op2 <= 0x8F) {
        int64_t rel = (int64_t)fetch_int(4, true);
        if (cond(op2 & 0xF)) rip += rel;
        return;
    }
    if (op2 >= 0x40 && op2 <= 0x4F) {  // cmovcc
        Rm rm = decode();
        if (cond(op2 & 0xF))
            set_reg(rm.reg, rm_get(rm, opsize, rex_present), opsize, rex_present);
        return;
    }
    if (op2 >= 0x90 && op2 <= 0x9F) {  // setcc
        Rm rm = decode();
        rm_set(rm, cond(op2 & 0xF) ? 1 : 0, 1, rex_present);
        return;
    }
    if (op2 == 0xB6 || op2 == 0xB7 || op2 == 0xBE || op2 == 0xBF) {
        int src_size = (op2 == 0xB6 || op2 == 0xBE) ? 1 : 2;
        Rm rm = decode();
        uint64_t v = rm_get(rm, src_size, rex_present);
        if (op2 == 0xBE || op2 == 0xBF) v = (uint64_t)sext(v, src_size * 8);
        set_reg(rm.reg, v, opsize, rex_present);
        return;
    }
    if (op2 == 0xAF) {  // imul r, r/m
        Rm rm = decode();
        __int128 r = (__int128)sext(get_reg(rm.reg, opsize, rex_present), opsize * 8) *
                     sext(rm_get(rm, opsize, rex_present), opsize * 8);
        set_reg(rm.reg, (uint64_t)r, opsize, rex_present);
        cf = of = !(r >= -((__int128)1 << (opsize * 8 - 1)) &&
                    r < ((__int128)1 << (opsize * 8 - 1)));
        set_szpf((uint64_t)r, opsize * 8);
        return;
    }
    if (op2 == 0xBC || op2 == 0xBD) {  // bsf/tzcnt, bsr/lzcnt
        Rm rm = decode();
        uint64_t src = rm_get(rm, opsize, rex_present) & mask_bits(opsize * 8);
        uint64_t result;
        if (prefix == 0xF3) {  // tzcnt / lzcnt
            if (op2 == 0xBC) result = src ? __builtin_ctzll(src) : opsize * 8;
            else result = src ? __builtin_clzll(src) - (64 - opsize * 8) : opsize * 8;
            set_reg(rm.reg, result, opsize, rex_present);
            cf = src == 0;
            set_szpf(result, opsize * 8);
        } else {
            zf = src == 0;
            if (src) {
                result = op2 == 0xBC ? __builtin_ctzll(src)
                                      : 63 - __builtin_clzll(src);
                set_reg(rm.reg, result, opsize, rex_present);
            }
        }
        return;
    }
    if (op2 == 0xB8) {  // popcnt
        if (prefix != 0xF3) throw UnsupportedOpcode(op2, start, "0F B8 w/o F3");
        Rm rm = decode();
        uint64_t src = rm_get(rm, opsize, rex_present) & mask_bits(opsize * 8);
        uint64_t r = __builtin_popcountll(src);
        set_reg(rm.reg, r, opsize, rex_present);
        cf = of = sf = af = pf = false;
        zf = src == 0;
        return;
    }
    if (op2 == 0xA3 || op2 == 0xAB || op2 == 0xB3 || op2 == 0xBB || op2 == 0xBA) {
        int kind = op2 == 0xA3 ? 0 : op2 == 0xAB ? 1 : op2 == 0xB3 ? 2 : 3;  // bt bts btr btc
        Rm rm = decode();
        int64_t index;
        if (op2 == 0xBA) {
            if ((rm.reg & 7) < 4) throw UnsupportedOpcode(op2, start, "0F BA /digit");
            kind = (rm.reg & 7) - 4;
            index = (int64_t)fetch1();
        } else index = sext(get_reg(rm.reg, opsize, rex_present), opsize * 8);
        int bits = opsize * 8;
        if (rm.is_reg) {
            int bit = (int)(index & (bits - 1));
            uint64_t v = get_reg((int)rm.where, opsize, rex_present);
            cf = (v >> bit) & 1;
            if (kind == 1) v |= 1ull << bit;
            else if (kind == 2) v &= ~(1ull << bit);
            else if (kind == 3) v ^= 1ull << bit;
            if (kind) set_reg((int)rm.where, v, opsize, rex_present);
        } else {
            uint64_t addr = rm.where + (uint64_t)(index / 8);
            int bit = (int)(index & 7);
            uint64_t v = read_int(addr, 1);
            cf = (v >> bit) & 1;
            if (kind == 1) v |= 1u << bit;
            else if (kind == 2) v &= ~(1u << bit);
            else if (kind == 3) v ^= 1u << bit;
            if (kind) write_int(addr, v, 1);
        }
        return;
    }
    if (op2 == 0xC0 || op2 == 0xC1) {  // xadd
        int size = op2 == 0xC0 ? 1 : opsize;
        Rm rm = decode();
        uint64_t a = rm_get(rm, size, rex_present), b = get_reg(rm.reg, size, rex_present);
        rm_set(rm, alu(0, a, b, size * 8), size, rex_present);
        set_reg(rm.reg, a, size, rex_present);
        return;
    }
    if (op2 == 0xB0 || op2 == 0xB1) {  // cmpxchg
        int size = op2 == 0xB0 ? 1 : opsize;
        Rm rm = decode();
        uint64_t acc = get_reg(0, size, false), dst = rm_get(rm, size, rex_present);
        alu(7, acc, dst, size * 8);
        if (acc == dst) rm_set(rm, get_reg(rm.reg, size, rex_present), size, rex_present);
        else set_reg(0, dst, size, false);
        return;
    }
    if (op2 == 0xC3) {  // movnti (non-temporal store, plain here)
        Rm rm = decode();
        if (rm.is_reg || prefix != 0)
            throw UnsupportedOpcode(op2, start, "0F C3");
        write_int(rm.where, get_reg(rm.reg, opsize, rex_present), opsize);
        return;
    }
    if (op2 == 0xC7) {  // cmpxchg8b/16b, rdrand/rdseed, xsavec/s
        Rm rm = decode();
        int digit = rm.reg & 7;
        if ((digit == 3 || digit == 4 || digit == 5) && !rm.is_reg &&
            prefix == 0) {
            // XRSTORS / XSAVEC / XSAVES: compacted format, mask
            // EDX:EAX.  Supervisor state is empty in this model,
            // so XSAVES/XRSTORS match the compacted user format.
            uint64_t xmask = (reg[0] & 0xFFFFFFFFull) |
                             ((reg[2] & 0xFFFFFFFFull) << 32);
            if (digit == 3) {
                xrstor_from(rm.where, xmask, true, start);
            } else {
                auto area = xsave_area(xmask, true);
                write(rm.where, area.data(), area.size());
            }
            return;
        }
        if (digit == 7 && rm.is_reg && prefix == 0xF3) {
            set_reg((int)rm.where, 0, opsize, rex_present);  // rdpid
            return;
        }
        if (digit == 1 && !rm.is_reg) {
            if (rex & 8) {  // cmpxchg16b: rdx:rax vs m128, rcx:rbx new
                uint64_t lo = read_int(rm.where, 8), hi = read_int(rm.where + 8, 8);
                if (lo == reg[0] && hi == reg[2]) {
                    write_int(rm.where, reg[3], 8);
                    write_int(rm.where + 8, reg[1], 8);
                    zf = true;
                } else { reg[0] = lo; reg[2] = hi; zf = false; }
            } else {
                uint64_t cur = read_int(rm.where, 8);
                uint64_t acc = ((reg[2] & 0xFFFFFFFFull) << 32) | (reg[0] & 0xFFFFFFFFull);
                if (cur == acc) {
                    write_int(rm.where,
                              ((reg[1] & 0xFFFFFFFFull) << 32) | (reg[3] & 0xFFFFFFFFull), 8);
                    zf = true;
                } else {
                    set_reg(0, cur & 0xFFFFFFFFull, 4, false);
                    set_reg(2, cur >> 32, 4, false);
                    zf = false;
                }
            }
            return;
        }
        if ((digit == 6 || digit == 7) && rm.is_reg) {  // rdrand/rdseed stub
            static uint64_t s = 0x9E3779B97F4A7C15ull;
            s ^= s << 13; s ^= s >> 7; s ^= s << 17;
            set_reg((int)rm.where, s, opsize, rex_present);
            cf = true;
            return;
        }
        throw UnsupportedOpcode(op2, start, "0F C7 /digit");
    }
    if (op2 >= 0xC8 && op2 <= 0xCF) {  // bswap
        int idx = (op2 - 0xC8) | (b_bit << 3);
        int size = opsize == 2 ? 4 : opsize;
        uint64_t v = get_reg(idx, size, false), r = 0;
        for (int i = 0; i < size; ++i) r = (r << 8) | ((v >> (8 * i)) & 0xFF);
        set_reg(idx, r, size, false);
        return;
    }
    if (op2 == 0xA2) {  // cpuid (identical table to Python _CPUID:
        // advertised bits are exactly the implemented subset)
        uint64_t leaf = reg[0] & 0xFFFFFFFFull;
        uint64_t sub = reg[1] & 0xFFFFFFFFull;
        uint64_t a = 0, b = 0, c_ = 0, d = 0;
        if (leaf == 0) {
            a = 0x1E; b = 0x756E6547; d = 0x49656E69; c_ = 0x6C65746E;
        } else if (leaf == 1) {
            a = 0x000906E9; b = 0x00020800;
            // SSE3 PCLMULQDQ SSSE3 FMA CMPXCHG16B SSE4.1 SSE4.2
            // MOVBE POPCNT AES XSAVE OSXSAVE AVX F16C RDRAND
            c_ = (1ull<<0)|(1ull<<1)|(1ull<<9)|(1ull<<12)|(1ull<<13)|
                 (1ull<<19)|(1ull<<20)|(1ull<<22)|(1ull<<23)|
                 (1ull<<25)|(1ull<<26)|(1ull<<27)|(1ull<<28)|
                 (1ull<<29)|(1ull<<30);
            // FPU TSC CX8 CMOV CLFSH MMX FXSR SSE SSE2 HTT
            d = (1ull<<0)|(1ull<<4)|(1ull<<8)|(1ull<<15)|(1ull<<19)|
                (1ull<<23)|(1ull<<24)|(1ull<<25)|(1ull<<26)|(1ull<<28);
        } else if (leaf == 7 && sub == 0) {
            a = 1;
            // FSGSBASE BMI1 AVX2 BMI2 ERMS AVX512F/DQ RDSEED ADX
            // IFMA CLFLUSHOPT CLWB CD SHA BW VL
            b = (1ull<<0)|(1ull<<3)|(1ull<<5)|(1ull<<8)|(1ull<<9)|
                (1ull<<16)|(1ull<<17)|(1ull<<18)|(1ull<<19)|
                (1ull<<21)|(1ull<<23)|(1ull<<24)|(1ull<<28)|
                (1ull<<29)|(1ull<<30)|(1ull<<31);
            // VBMI VBMI2 GFNI VAES VPCLMULQDQ VNNI BITALG
            // VPOPCNTDQ RDPID MOVDIRI MOVDIR64B ENQCMD
            c_ = (1ull<<1)|(1ull<<6)|(1ull<<8)|(1ull<<9)|(1ull<<10)|
                 (1ull<<11)|(1ull<<12)|(1ull<<14)|(1ull<<22)|
                 (1ull<<27)|(1ull<<28)|(1ull<<29);
            // VP2INTERSECT AMX-BF16 FP16 AMX-TILE AMX-INT8
            // (CET-IBT bit 20 stays clear: no IBT enforcement)
            d = (1ull<<8)|(1ull<<22)|(1ull<<23)|(1ull<<24)|
                (1ull<<25);
        } else if (leaf == 7 && sub == 1) {
            // SHA512 SM3 SM4 AVX-VNNI AVX512-BF16 (AMX-FP16
            // EAX.21 / AVX10 EDX.19 / AMX-COMPLEX EDX.8 clear)
            a = (1ull<<0)|(1ull<<1)|(1ull<<2)|(1ull<<4)|(1ull<<5);
            d = 1ull << 4;                  // AVX-VNNI-INT8
        } else if (leaf == 0xD && sub == 0) {
            a = 0x600E7; b = 10688; c_ = 10688;
        } else if (leaf == 0xD && sub == 1) {
            // XSAVEOPT/XSAVEC/XGETBV1/XSAVES/XFD; compacted size
            a = 0x1F; b = 10688;
        } else if (leaf == 0xD && sub == 2) {
            a = 256; b = 576;               // AVX
        } else if (leaf == 0xD && sub == 5) {
            a = 64; b = 832;                // opmask
        } else if (leaf == 0xD && sub == 6) {
            a = 512; b = 896;               // ZMM_Hi256
        } else if (leaf == 0xD && sub == 7) {
            a = 1024; b = 1408;             // Hi16_ZMM
        } else if (leaf == 0xD && sub == 17) {
            a = 64; b = 2432;               // XTILECFG
        } else if (leaf == 0xD && sub == 18) {
            a = 8192; b = 2496;             // XTILEDATA
        } else if (leaf == 0x1D && sub == 0) {
            a = 1;                          // max palette
        } else if (leaf == 0x1D && sub == 1) {
            // total 8192, per-tile 1024, row 64, 8 names, 16 rows
            a = 8192 | (1024ull << 16);
            b = 64 | (8ull << 16); c_ = 16;
        } else if (leaf == 0x1E && sub == 0) {
            b = 16 | (64ull << 8);          // TMUL max K / max N
        } else if (leaf == 0x80000000ull) {
            a = 0x80000001ull;
        } else if (leaf == 0x80000001ull) {
            c_ = (1ull<<0)|(1ull<<5);       // LAHF/SAHF LZCNT
            d = (1ull<<27)|(1ull<<29);      // RDTSCP LM
        }
        reg[0] = a; reg[3] = b; reg[1] = c_; reg[2] = d;
        return;
    }
    if (op2 == 0x31) {  // rdtsc
        tsc_ += 1000;
        reg[0] = tsc_ & 0xFFFFFFFFull; reg[2] = (tsc_ >> 32) & 0xFFFFFFFFull;
        return;
    }
    if (op2 == 0x0B) throw Trap("ud2", start);
    if (op2 == 0xFF || op2 == 0xB9) throw Trap("ud0/ud1", start);
    if (op2 == 0x05) throw Trap("syscall", start);
    if (op2 == 0x06 || op2 == 0x08 || op2 == 0x09 || op2 == 0x37) return;
    if (op2 == 0x30) {  // wrmsr stub (IA32_XFD/XFD_ERR live)
        uint64_t msr = reg[1] & 0xFFFFFFFFull;
        uint64_t val = (reg[0] & 0xFFFFFFFFull) |
                       ((reg[2] & 0xFFFFFFFFull) << 32);
        if (msr == 0x1C4) xfd = val & (3ull << 17);
        else if (msr == 0x1C5) xfd_err = val & (3ull << 17);
        else if (msr == 0x6A0) cet_u = val;        // IA32_U_CET
        else if (msr == 0x6A2) cet_s = val;        // IA32_S_CET
        else if (msr >= 0x6A4 && msr <= 0x6A7)     // PL0..3_SSP
            pl_ssp[msr - 0x6A4] = val;
        return;
    }
    if (op2 == 0x32 || op2 == 0x33) {  // rdmsr/rdpmc stub
        uint64_t msr = reg[1] & 0xFFFFFFFFull, val = 0;
        if (op2 == 0x32 && msr == 0x1C4) val = xfd;
        else if (op2 == 0x32 && msr == 0x1C5) val = xfd_err;
        else if (op2 == 0x32 && msr == 0x6A0) val = cet_u;
        else if (op2 == 0x32 && msr == 0x6A2) val = cet_s;
        else if (op2 == 0x32 && msr >= 0x6A4 && msr <= 0x6A7)
            val = pl_ssp[msr - 0x6A4];
        reg[0] = val & 0xFFFFFFFFull;
        reg[2] = (val >> 32) & 0xFFFFFFFFull;
        return;
    }
    if (op2 == 0x20 || op2 == 0x21) { Rm rm = decode(); if (rm.is_reg) reg[rm.where] = 0; return; }
    if (op2 == 0x22 || op2 == 0x23) { decode(); return; }
    if (op2 == 0x00 || op2 == 0x02 || op2 == 0x03) {
        Rm rm = decode();
        if (op2 != 0x00) { set_reg(rm.reg, 0, opsize, rex_present); zf = false; }
        else if ((rm.reg & 7) <= 1) rm_set(rm, 0, 2, rex_present);
        return;
    }
    if (op2 == 0x01) {
        Rm rm = decode();
        int digit = rm.reg & 7;
        if (prefix == 0xF3 && digit == 5 && !rm.is_reg) {
            // RSTORSSP m64: verify restore token (bit0=1, bit1=0,
            // recorded SSP 8 bytes above the token), replace
            // with previous-SSP token (old SSP | 3), SSP := it.
            // Nop while shadow stacks are disabled.
            if (cet_shstk_en()) {
                if (rm.where & 7) throw Trap("gp", start);
                uint64_t token = read_int(rm.where, 8);
                uint64_t home = ((token & ~1ull) - 8) & ~7ull;
                if ((token & 3) != 1 || home != rm.where)
                    throw Trap("cp", start);
                write_int(rm.where, ssp | 3, 8);
                ssp = rm.where;
                cf = (token & 4) != 0;
                zf = pf = af = of = sf = false;
            }
            return;
        }
        if (prefix == 0xF3 && digit == 5 && rm.is_reg &&
            (rm.where == 0 || rm.where == 2)) {
            if (rm.where == 0) {
                // SETSSBSY: supervisor token at IA32_PL0_SSP must
                // hold its own address (busy clear); mark busy,
                // SSP := IA32_PL0_SSP.
                if (cet_s & 1) {
                    uint64_t addr = pl_ssp[0];
                    if (read_int(addr, 8) != addr)
                        throw Trap("cp", start);
                    write_int(addr, addr | 1, 8);
                    ssp = addr;
                }
            } else if (cet_shstk_en()) {
                // SAVEPREVSSP: pop previous-SSP token at SSP
                // (bits 1:0 = 11), leave restore token
                // (prev | 1) at prev - 8 (CF = 4-byte hole).
                uint64_t token = read_int(ssp, 8);
                if ((token & 3) != 3) throw Trap("cp", start);
                uint64_t prev = token & ~3ull;
                uint64_t hole = cf ? 4 : 0;
                write_int((prev - 8 - hole) & ~7ull, prev | 1, 8);
                ssp += 8;
            }
            return;
        }
        if (rm.is_reg) {
            if (digit == 2 && rm.where == 0) {  // xgetbv
                uint64_t ecx = reg[1] & 0xFFFFFFFFull;
                if (ecx > 1) throw Trap("gp", start);
                reg[0] = 0x600E7; reg[2] = 0;  // XCR0 / XSS mask
            }
            else if (digit == 7 && rm.where == 1) {
                tsc_ += 1000;
                reg[0] = tsc_ & 0xFFFFFFFFull; reg[2] = (tsc_ >> 32) & 0xFFFFFFFFull;
                reg[1] = 0;
            }
        } else if (digit == 4) rm_set(rm, 0, 2, rex_present);
        return;
    }
    if (op2 == 0x0D) { decode(); return; }
    if (op2 >= 0x18 && op2 <= 0x1F) {
        Rm rm = decode();
        if (op2 == 0x1E && prefix == 0xF3 && rm.is_reg && (rm.reg & 7) == 1 &&
            cet_shstk_en())
            // RDSSPD/Q; disabled = nop, register unchanged.
            set_reg((int)rm.where, ssp, (rex & 8) ? 8 : 4,
                    rex_present);
        return;
    }
    if (op2 == 0xAE) {
        Rm rm = decode();
        int digit = rm.reg & 7;
        if (rm.is_reg) {
            if (prefix == 0xF3 && digit == 5) {
                // INCSSPD/Q: SSP += (count & 0xFF) * 8; nop
                // while shadow stacks are disabled.
                if (cet_shstk_en())
                    ssp += (reg[rm.where] & 0xFF) * 8;
                return;
            }
            if (prefix == 0xF3 && digit <= 3) {
                if (digit == 0) reg[rm.where] = fs_base;
                else if (digit == 1) fs_base = reg[rm.where];
                else if (digit == 2) reg[rm.where] = gs_base;
                else gs_base = reg[rm.where];
            }
            return;
        }
        // XSAVE area: standard format here (10688 bytes: legacy
        // 512 + header 64 + AVX 256 @576 + opmask 64 @832 +
        // ZMM_Hi256 512 @896 + Hi16_ZMM 1024 @1408 + XTILECFG
        // 64 @2432 + XTILEDATA 8192 @2496); mask = EDX:EAX &
        // 0x600E7.  Compacted forms are 0F C7 /3-/5.
        uint64_t xmask = (reg[0] & 0xFFFFFFFFull) |
                         ((reg[2] & 0xFFFFFFFFull) << 32);
        if (digit == 0) {             // fxsave (legacy 512)
            auto area = xsave_area(0x3, false);
            write(rm.where, area.data(), 512);
        } else if (digit == 6 && prefix == 0xF3) {
            // CLRSSBSY m64: token must be its own address | 1;
            // clear busy, SSP := 0, CF=0.  Mismatch: CF=1,
            // token unchanged, SSP := 0 (Intel).  OF/SF/ZF/AF/PF
            // clear either way.
            if (cet_s & 1) {
                if (read_int(rm.where, 8) == (rm.where | 1)) {
                    write_int(rm.where, rm.where, 8);
                    cf = false;
                } else cf = true;
                ssp = 0;
                zf = pf = af = of = sf = false;
            }
        } else if (digit == 4 || (digit == 6 && prefix != 0x66)) {
            auto area = xsave_area(xmask, false);  // xsave/xsaveopt
            write(rm.where, area.data(), area.size());
        } else if (digit == 1) {      // fxrstor
            auto area = read(rm.where, 512);
            std::memcpy(&fpu_cw, area.data(), 2);
            std::memcpy(&fpu_sw, area.data() + 2, 2);
            std::memcpy(&mxcsr, area.data() + 24, 4);
            for (int i = 0; i < 16; ++i) {
                ymm[i] = Vec256{};
                std::memcpy(ymm[i].w, area.data() + 160 + i * 16, 16);
                std::memcpy(zmm[i].w, ymm[i].w, 16);
            }
        } else if (digit == 5) {      // xrstor (either format)
            xrstor_from(rm.where, xmask, false, start);
        } else if (digit == 2) mxcsr = (uint32_t)read_int(rm.where, 4);
        else if (digit == 3) write_int(rm.where, mxcsr, 4);
        return;
    }
    VecCtx c; c.prefix = prefix; c.rex = rex; c.rex_present = rex_present;
    c.seg_base = seg_base; c.addr32 = addr32; c.start = start; c.map = 1;
    if (exec_sse(op2, c)) return;
    throw UnsupportedOpcode(op2, start, "0F");
}
// ---- SSE / AVX (unified; VecCtx.vex distinguishes VEX forms) ----
namespace {
uint64_t lane(const Vec256& v, int i, int bytes) {
    uint64_t r = 0;
    const uint8_t* p = reinterpret_cast<const uint8_t*>(v.w) + i * bytes;
    for (int j = bytes - 1; j >= 0; --j) r = (r << 8) | p[j];
    return r;
}
void set_lane(Vec256& v, int i, int bytes, uint64_t val) {
    uint8_t* p = reinterpret_cast<uint8_t*>(v.w) + i * bytes;
    for (int j = 0; j < bytes; ++j) p[j] = (val >> (8 * j)) & 0xFF;
}
float lf(const Vec256& v, int i) { return f32_of((uint32_t)lane(v, i, 4)); }
double ld(const Vec256& v, int i) { return f64_of(lane(v, i, 8)); }
int64_t clampi(int64_t v, int64_t lo, int64_t hi) {
    return v < lo ? lo : v > hi ? hi : v;
}
// ---- GFNI / binary16 helpers (Python _gf_* / _h_*) -------------------
// GF(2^8) multiply, AES polynomial x^8+x^4+x^3+x+1 (0x11B).
int gf_mul8(int a, int b) {
    int r = 0;
    while (b) {
        if (b & 1) r ^= a;
        a = ((a << 1) ^ (a & 0x80 ? 0x1B : 0)) & 0xFF;
        b >>= 1;
    }
    return r;
}
int gf_inv8(int a) {
    if (a == 0) return 0;
    int r = 1, base = a, e = 254;
    while (e) {
        if (e & 1) r = gf_mul8(r, base);
        base = gf_mul8(base, base);
        e >>= 1;
    }
    return r;
}
// One GF2P8AFFINEQB/INVQB byte: optional GF inverse, then output
// bit (7-i) = parity(matrix byte i & x), XOR imm8 (native-verified
// orientation, as Python).
int gf_affine_byte(int x, uint64_t matrix_qword, int imm, bool inverse) {
    if (inverse) x = gf_inv8(x);
    int out = 0;
    for (int i = 0; i < 8; ++i) {
        int row = (int)((matrix_qword >> (8 * i)) & 0xFF);
        if (__builtin_parity((unsigned)(row & x))) out |= 1 << (7 - i);
    }
    return out ^ imm;
}
// kind: 0 mul, 1 affine, 2 affineinv.  src1 = input bytes, src2 =
// multiplier bytes (mul) or per-qword matrix (affine).
void gfni_exec_bytes(int kind, const uint8_t* src1, const uint8_t* src2,
                     uint8_t* out, int width_bytes, int imm) {
    for (int base = 0; base < width_bytes; base += 8) {
        uint64_t matrix = 0;
        std::memcpy(&matrix, src2 + base, 8);
        for (int k = 0; k < 8; ++k) {
            int x = src1[base + k];
            out[base + k] = (uint8_t)(kind == 0
                ? gf_mul8(x, src2[base + k])
                : gf_affine_byte(x, matrix, imm, kind == 2));
        }
    }
}


// ---- exact directed rounding (EVEX embedded rounding) -------------
// Minimal magnitude bigint (little-endian words) so directed
// rounding of binary32/64 add/sub/mul/div/FMA/sqrt/converts is
// exact on every host (no long double, no fesetround: the guest
// rounding mode must not leak into host arithmetic).  Only the
// directed path (mode != 0) uses this; RN keeps the hardware
// fast path.  Mirrors Python _round_fraction_to_bits & friends.
// mode: 0 RNE, 1 RD (toward -inf), 2 RU (toward +inf), 3 RZ.
struct Big {
    std::vector<uint64_t> w;          // trimmed, empty = 0
    void trim() {
        while (!w.empty() && w.back() == 0) w.pop_back();
    }
    bool zero() const { return w.empty(); }
    int bitlen() const {
        if (w.empty()) return 0;
        return (int)(w.size() - 1) * 64 +
               64 - __builtin_clzll(w.back());
    }
    bool bit(int i) const {
        size_t wi = (size_t)i / 64;
        return wi < w.size() && ((w[wi] >> (i % 64)) & 1);
    }
};
Big big_u128(__uint128_t v) {
    Big b;
    if (v) {
        b.w.push_back((uint64_t)v);
        if (v >> 64) b.w.push_back((uint64_t)(v >> 64));
    }
    return b;
}
int big_cmp(const Big& a, const Big& b) {
    if (a.w.size() != b.w.size())
        return a.w.size() > b.w.size() ? 1 : -1;
    for (size_t i = a.w.size(); i-- > 0;)
        if (a.w[i] != b.w[i]) return a.w[i] > b.w[i] ? 1 : -1;
    return 0;
}
Big big_shl(const Big& a, int s) {
    if (a.zero() || s == 0) return a;
    Big r;
    r.w.assign((size_t)s / 64, 0);
    int bs = s % 64;
    uint64_t carry = 0;
    for (uint64_t x : a.w) {
        r.w.push_back(bs ? (x << bs) | carry : x);
        carry = bs ? x >> (64 - bs) : 0;
    }
    if (carry) r.w.push_back(carry);
    r.trim();
    return r;
}
Big big_shr(const Big& a, int s) {
    Big r;
    size_t ws = (size_t)s / 64;
    int bs = s % 64;
    for (size_t i = ws; i < a.w.size(); ++i) {
        uint64_t lo = a.w[i] >> bs;
        uint64_t hi = bs && i + 1 < a.w.size()
                          ? a.w[i + 1] << (64 - bs)
                          : 0;
        r.w.push_back(lo | hi);
    }
    r.trim();
    return r;
}
Big big_add(const Big& a, const Big& b) {
    Big r;
    __uint128_t carry = 0;
    size_t n = std::max(a.w.size(), b.w.size());
    for (size_t i = 0; i < n; ++i) {
        __uint128_t s = carry + (i < a.w.size() ? a.w[i] : 0) +
                        (i < b.w.size() ? b.w[i] : 0);
        r.w.push_back((uint64_t)s);
        carry = s >> 64;
    }
    if (carry) r.w.push_back((uint64_t)carry);
    r.trim();
    return r;
}
Big big_sub(const Big& a, const Big& b) {   // requires a >= b
    Big r;
    __int128 borrow = 0;
    for (size_t i = 0; i < a.w.size(); ++i) {
        __int128 d = (__int128)a.w[i] - borrow -
                     (i < b.w.size() ? (__int128)b.w[i] : 0);
        r.w.push_back((uint64_t)d);
        borrow = d < 0 ? 1 : 0;
    }
    r.trim();
    return r;
}
// Quotient/remainder by binary long division (sizes here are at
// most a few thousand bits and directed rounding is rare).
void big_divmod(const Big& n, const Big& d, Big& q, Big& r) {
    q = Big();
    r = Big();
    for (int i = n.bitlen() - 1; i >= 0; --i) {
        r = big_shl(r, 1);
        if (n.bit(i)) {
            if (r.w.empty()) r.w.push_back(0);
            r.w[0] |= 1;
        }
        if (big_cmp(r, d) >= 0) {
            r = big_sub(r, d);
            size_t wi = (size_t)i / 64;
            if (q.w.size() <= wi) q.w.resize(wi + 1, 0);
            q.w[wi] |= 1ull << (i % 64);
        }
    }
    q.trim();
    r.trim();
}
bool round_up_mag(bool sign, int mode, uint64_t q_lsb, int cmp2) {
    // cmp2: dropped remainder vs half ulp (-1/0/+1), remainder > 0
    if (mode == 0) return cmp2 > 0 || (cmp2 == 0 && (q_lsb & 1));
    if (mode == 1) return sign;               // toward -inf
    if (mode == 2) return !sign;              // toward +inf
    return false;                             // toward zero
}
// Round exact sign * mag * 2^exp to the format; returns bits.
uint64_t round_exact_bits(bool sign, const Big& mag, int exp,
                          int exp_bits, int frac_bits, int mode,
                          bool neg_zero) {
    uint64_t sign_bit = 1ull << (exp_bits + frac_bits);
    int bias = (1 << (exp_bits - 1)) - 1;
    int emax = bias, emin = 1 - bias;
    uint64_t inf_bits = (uint64_t)((1 << exp_bits) - 1) << frac_bits;
    auto overflow = [&]() {
        bool saturate = mode == 3 || (mode == 1 && !sign) ||
                        (mode == 2 && sign);
        return (sign ? sign_bit : 0) |
               (saturate ? inf_bits - 1 : inf_bits);
    };
    if (mag.zero()) return neg_zero ? sign_bit : 0;
    int e = mag.bitlen() - 1 + exp;
    if (e > emax) return overflow();
    int ulp_exp = e >= emin ? e - frac_bits : emin - frac_bits;
    int shift = exp - ulp_exp;        // q = mag * 2^shift, rounded
    Big q;
    int cmp2 = -2;                    // -2 = exact
    if (shift >= 0) {
        q = big_shl(mag, shift);
    } else {
        int s = -shift;
        q = big_shr(mag, s);
        Big rem = big_sub(mag, big_shl(q, s));
        if (!rem.zero()) {
            Big twice = big_shl(rem, 1);
            Big den = big_shl(big_u128(1), s);
            cmp2 = big_cmp(twice, den);
        }
    }
    if (cmp2 != -2 &&
        round_up_mag(sign, mode, q.w.empty() ? 0 : q.w[0] & 1, cmp2)) {
        q = big_add(q, big_u128(1));
        if (e >= emin && q.bitlen() > frac_bits + 1) {
            q = big_shr(q, 1);
            if (++e > emax) return overflow();
        }
    }
    uint64_t qv = q.w.empty() ? 0 : q.w[0];
    if (e >= emin)
        return (sign ? sign_bit : 0) |
               ((uint64_t)(e + bias) << frac_bits) |
               (qv & ((1ull << frac_bits) - 1));
    return (sign ? sign_bit : 0) | qv;
}
// Round exact sign * (num/den) * 2^exp to the format.
uint64_t round_rational_bits(bool sign, const Big& num,
                             const Big& den, int exp, int exp_bits,
                             int frac_bits, int mode, bool neg_zero) {
    uint64_t sign_bit = 1ull << (exp_bits + frac_bits);
    int bias = (1 << (exp_bits - 1)) - 1;
    int emax = bias, emin = 1 - bias;
    uint64_t inf_bits = (uint64_t)((1 << exp_bits) - 1) << frac_bits;
    auto overflow = [&]() {
        bool saturate = mode == 3 || (mode == 1 && !sign) ||
                        (mode == 2 && sign);
        return (sign ? sign_bit : 0) |
               (saturate ? inf_bits - 1 : inf_bits);
    };
    if (num.zero()) return neg_zero ? sign_bit : 0;
    // e with 2^e <= num/den * 2^exp < 2^(e+1)
    int e = num.bitlen() - den.bitlen() + exp;
    auto ge_pow2 = [&](int ee) {
        int t = exp - ee;
        if (t >= 0) return big_cmp(big_shl(num, t), den) >= 0;
        return big_cmp(num, big_shl(den, -t)) >= 0;
    };
    while (!ge_pow2(e)) --e;
    while (ge_pow2(e + 1)) ++e;
    if (e > emax) return overflow();
    int ulp_exp = e >= emin ? e - frac_bits : emin - frac_bits;
    int t = exp - ulp_exp;
    Big n2 = t >= 0 ? big_shl(num, t) : num;
    Big d2 = t >= 0 ? den : big_shl(den, -t);
    Big q, r;
    big_divmod(n2, d2, q, r);
    if (!r.zero() &&
        round_up_mag(sign, mode, q.w.empty() ? 0 : q.w[0] & 1,
                     big_cmp(big_shl(r, 1), d2))) {
        q = big_add(q, big_u128(1));
        if (e >= emin && q.bitlen() > frac_bits + 1) {
            q = big_shr(q, 1);
            if (++e > emax) return overflow();
        }
    }
    uint64_t qv = q.w.empty() ? 0 : q.w[0];
    if (e >= emin)
        return (sign ? sign_bit : 0) |
               ((uint64_t)(e + bias) << frac_bits) |
               (qv & ((1ull << frac_bits) - 1));
    return (sign ? sign_bit : 0) | qv;
}
struct FpParts {
    bool sign;
    uint64_t mant;                    // integer mantissa
    int exp;                          // value = mant * 2^exp
    bool inf, nan;
};
FpParts fp_parts(uint64_t bits, bool pd) {
    int frac_bits = pd ? 52 : 23;
    int exp_bits = pd ? 11 : 8;
    int bias = pd ? 1023 : 127;
    bool sign = (bits >> (exp_bits + frac_bits)) & 1;
    int e = (int)((bits >> frac_bits) & ((1ull << exp_bits) - 1));
    uint64_t frac = bits & ((1ull << frac_bits) - 1);
    if (e == (1 << exp_bits) - 1)
        return {sign, frac, 0, frac == 0, frac != 0};
    if (e == 0)
        return {sign, frac, 1 - bias - frac_bits, false, false};
    return {sign, frac | (1ull << frac_bits), e - bias - frac_bits,
            false, false};
}
// Signed exact sum of two terms sign_i * mag_i * 2^exp_i, rounded.
uint64_t round_sum2_bits(bool s1, const Big& m1, int e1, bool s2,
                         const Big& m2, int e2, int exp_bits,
                         int frac_bits, int mode, bool neg_zero) {
    int e = std::min(e1, e2);
    Big a = big_shl(m1, e1 - e), b = big_shl(m2, e2 - e);
    if (s1 == s2)
        return round_exact_bits(s1, big_add(a, b), e, exp_bits,
                                frac_bits, mode, neg_zero);
    int cmp = big_cmp(a, b);
    if (cmp == 0)
        return round_exact_bits(false, Big(), 0, exp_bits, frac_bits,
                                mode, neg_zero);
    if (cmp > 0)
        return round_exact_bits(s1, big_sub(a, b), e, exp_bits,
                                frac_bits, mode, false);
    return round_exact_bits(s2, big_sub(b, a), e, exp_bits,
                            frac_bits, mode, false);
}
// One directed add/sub/mul/div lane on raw bits (Python
// _fp_arith_lane).  op: 0 add, 1 sub, 2 mul, 3 div.
uint64_t fp_arith_lane_bits(int op, uint64_t xb, uint64_t yb, bool pd,
                            int mode) {
    int exp_bits = pd ? 11 : 8, frac_bits = pd ? 52 : 23;
    uint64_t sign_bit = 1ull << (exp_bits + frac_bits);
    uint64_t inf_bits = (uint64_t)((1 << exp_bits) - 1) << frac_bits;
    uint64_t qnan = inf_bits | (1ull << (frac_bits - 1));
    FpParts x = fp_parts(xb, pd), y = fp_parts(yb, pd);
    if (x.nan || y.nan) return qnan;
    if (op == 0 || op == 1) {
        bool y_sign = y.sign != (op == 1);
        if (x.inf || y.inf) {
            if (x.inf && y.inf && x.sign != y_sign) return qnan;
            return x.inf ? xb : (yb ^ (op == 1 ? sign_bit : 0));
        }
        bool neg_zero = (x.sign && y_sign) ||
                        (mode == 1 && x.sign != y_sign);
        return round_sum2_bits(x.sign, big_u128(x.mant), x.exp,
                               y_sign, big_u128(y.mant), y.exp,
                               exp_bits, frac_bits, mode, neg_zero);
    }
    bool sign = x.sign != y.sign;
    if (op == 2) {
        if (x.inf || y.inf) {
            if (x.mant == 0 || y.mant == 0) return qnan;
            return (sign ? sign_bit : 0) | inf_bits;
        }
        return round_exact_bits(
            sign, big_u128((__uint128_t)x.mant * y.mant),
            x.exp + y.exp, exp_bits, frac_bits, mode, sign);
    }
    if (x.inf && y.inf) return qnan;
    if (x.inf) return (sign ? sign_bit : 0) | inf_bits;
    if (y.inf) return sign ? sign_bit : 0;
    if (y.mant == 0)
        return x.mant == 0 ? qnan
                           : (sign ? sign_bit : 0) | inf_bits;
    return round_rational_bits(sign, big_u128(x.mant),
                               big_u128(y.mant), x.exp - y.exp,
                               exp_bits, frac_bits, mode, sign);
}
// Correctly rounded sqrt on raw bits under mode (Python
// _fp_sqrt_lane): candidate from hardware sqrt, exact neighbour
// selection by squared comparison.
uint64_t fp_sqrt_lane_bits(uint64_t yb, bool pd, int mode) {
    int exp_bits = pd ? 11 : 8, frac_bits = pd ? 52 : 23;
    uint64_t inf_bits = (uint64_t)((1 << exp_bits) - 1) << frac_bits;
    uint64_t qnan = inf_bits | (1ull << (frac_bits - 1));
    FpParts y = fp_parts(yb, pd);
    if (y.nan) return qnan;
    if (y.sign && y.mant) return qnan;
    if (y.mant == 0 || y.inf) return yb;
    double yv = pd ? f64_of(yb) : (double)f32_of((uint32_t)yb);
    uint64_t cand = pd ? bits_of(std::sqrt(yv))
                       : bits_of((float)std::sqrt(yv));
    uint64_t best = 0;
    bool have = false;
    for (int delta = -3; delta <= 3; ++delta) {
        int64_t tb = (int64_t)cand + delta;
        if (tb <= 0 || (uint64_t)tb >= inf_bits) continue;
        FpParts t = fp_parts((uint64_t)tb, pd);
        Big sq = big_u128((__uint128_t)t.mant * t.mant);
        int sq_exp = 2 * t.exp;
        int e = std::min(sq_exp, y.exp);
        int cmp = big_cmp(big_shl(sq, sq_exp - e),
                          big_shl(big_u128(y.mant), y.exp - e));
        if (mode == 1 || mode == 3) {         // largest <= sqrt
            if (cmp <= 0 && (!have || (uint64_t)tb > best)) {
                best = (uint64_t)tb;
                have = true;
            }
        } else if (mode == 2) {               // smallest >= sqrt
            if (cmp >= 0 && (!have || (uint64_t)tb < best)) {
                best = (uint64_t)tb;
                have = true;
            }
        } else if (!have) {
            best = (uint64_t)tb;
            have = true;
        } else {
            // RNE via squared midpoint against current best
            FpParts b = fp_parts(best, pd);
            int me = std::min(t.exp, b.exp);
            Big s = big_add(big_shl(big_u128(t.mant), t.exp - me),
                            big_shl(big_u128(b.mant), b.exp - me));
            // mid2 = s^2 * 2^(2me-2); compare y against it
            Big s2;
            {
                // s fits in 128 bits (two <=53-bit mantissas
                // aligned within a few ulps)
                __uint128_t sv = s.w.empty() ? 0 : s.w[0];
                if (s.w.size() > 1) sv |= (__uint128_t)s.w[1] << 64;
                s2 = big_u128(sv * sv);
            }
            int e2 = std::min(2 * me - 2, y.exp);
            int mcmp = big_cmp(
                big_shl(big_u128(y.mant), y.exp - e2),
                big_shl(s2, 2 * me - 2 - e2));
            if (((uint64_t)tb > best && mcmp > 0) ||
                ((uint64_t)tb < best && mcmp < 0) ||
                (mcmp == 0 && !(tb & 1) && (best & 1)))
                best = (uint64_t)tb;
        }
    }
    return best;
}
// Round a finite double to an integer under mode; false when the
// rounded value falls outside [lo, hi] (caller substitutes the
// indefinite value).  Exact: the double is decomposed, never
// re-rounded through host FP.
bool round_int_mode_range(double val, int mode, int64_t lo,
                          int64_t hi, int64_t& out) {
    FpParts p = fp_parts(bits_of(val), true);
    if (p.inf || p.nan) return false;
    Big mag = big_u128(p.mant);
    Big q;
    int cmp2 = -2;
    if (p.exp >= 0) {
        q = big_shl(mag, p.exp);
    } else {
        int s = -p.exp;
        q = big_shr(mag, s);
        Big rem = big_sub(mag, big_shl(q, s));
        if (!rem.zero())
            cmp2 = big_cmp(big_shl(rem, 1), big_shl(big_u128(1), s));
    }
    if (cmp2 != -2 &&
        round_up_mag(p.sign, mode, q.w.empty() ? 0 : q.w[0] & 1,
                     cmp2))
        q = big_add(q, big_u128(1));
    if (q.bitlen() > 63) return false;
    uint64_t qv = q.w.empty() ? 0 : q.w[0];
    __int128 v = p.sign ? -(__int128)qv : (__int128)qv;
    if (v < lo || v > hi) return false;
    out = (int64_t)v;
    return true;
}

// One packed FP->integer convert lane as raw bits, exact
// (Python _fp_to_int_bits): the finite double (holding a
// binary32/64 exactly) is rounded once under mode (or
// truncated); out-of-range / NaN / infinite is the integer
// indefinite 0x8000... at the lane width, signed and unsigned
// alike.  Small negatives rounding/truncating to zero are in
// range for unsigned lanes; directed results below zero are not.
uint64_t fp_to_int_bits(double val, int mode, bool trunc, int lane,
                        bool signed_lane) {
    FpParts p = fp_parts(bits_of(val), true);
    uint64_t indefinite = 1ull << (lane - 1);
    if (p.inf || p.nan) return indefinite;
    Big mag = big_u128(p.mant);
    Big q;
    int cmp2 = -2;
    if (p.exp >= 0) {
        q = big_shl(mag, p.exp);
    } else {
        int s = -p.exp;
        q = big_shr(mag, s);
        Big rem = big_sub(mag, big_shl(q, s));
        if (!rem.zero())
            cmp2 = big_cmp(big_shl(rem, 1), big_shl(big_u128(1), s));
    }
    if (cmp2 != -2 &&
        round_up_mag(p.sign, trunc ? 3 : mode,
                     q.w.empty() ? 0 : q.w[0] & 1, cmp2))
        q = big_add(q, big_u128(1));
    if (q.bitlen() > 64) return indefinite;
    uint64_t qv = q.w.empty() ? 0 : q.w[0];
    if (p.sign && qv != 0) {
        if (!signed_lane) return indefinite;
        if (qv > (1ull << (lane - 1))) return indefinite;
        return (0ull - qv) & mask_bits(lane);
    }
    if (signed_lane) {
        if (qv > (uint64_t)((1ull << (lane - 1)) - 1))
            return indefinite;
    } else if (lane < 64 && qv > mask_bits(lane)) {
        return indefinite;
    }
    return qv & mask_bits(lane);
}

// AVX512DQ lane helpers (Python _fp_class_mask/_getmant_bits/
// _reduce_bits/_range_bits/_fixup_class/_fixup_action/
// _rcp14_bits), all on raw bits so NaN payloads survive.
Big big_mul(const Big& a, const Big& b) {
    Big r;
    if (a.zero() || b.zero()) return r;
    r.w.assign(a.w.size() + b.w.size(), 0);
    for (size_t i = 0; i < a.w.size(); ++i) {
        __uint128_t carry = 0;
        for (size_t j = 0; j < b.w.size(); ++j) {
            __uint128_t cur = (__uint128_t)a.w[i] * b.w[j] +
                              r.w[i + j] + carry;
            r.w[i + j] = (uint64_t)cur;
            carry = cur >> 64;
        }
        r.w[i + b.w.size()] = (uint64_t)carry;
    }
    r.trim();
    return r;
}
struct FpFmt {
    int exp_bits, frac_bits, bias;
    uint64_t sign_bit, inf_bits, quiet;
};
FpFmt fp_fmt(bool pd) {
    int eb = pd ? 11 : 8, fb = pd ? 52 : 23;
    return {eb, fb, pd ? 1023 : 127, 1ull << (eb + fb),
            (uint64_t)((1 << eb) - 1) << fb, 1ull << (fb - 1)};
}
int fp_class_mask(uint64_t bits, bool pd) {
    FpFmt f = fp_fmt(pd);
    bool sign = (bits & f.sign_bit) != 0;
    int exp = (int)((bits >> f.frac_bits) & ((1ull << f.exp_bits) - 1));
    uint64_t frac = bits & ((1ull << f.frac_bits) - 1);
    if (exp == (1 << f.exp_bits) - 1) {
        if (frac) return (frac & f.quiet) ? 0x01 : 0x80;
        return sign ? 0x10 : 0x08;
    }
    if (exp == 0 && frac == 0) return sign ? 0x04 : 0x02;
    int cls = 0;
    if (exp == 0) cls |= 0x20;
    if (sign) cls |= 0x40;
    return cls;
}
uint64_t getmant_bits(uint64_t bits, bool pd, int imm) {
    FpFmt f = fp_fmt(pd);
    uint64_t sign = bits & f.sign_bit;
    int exp = (int)((bits >> f.frac_bits) & ((1ull << f.exp_bits) - 1));
    uint64_t frac = bits & ((1ull << f.frac_bits) - 1);
    if (exp == (1 << f.exp_bits) - 1 && frac) return bits | f.quiet;
    int sc = (imm >> 2) & 3, interv = imm & 3;
    uint64_t out_sign = (sc & 1) ? 0 : sign;
    uint64_t one = (uint64_t)f.bias << f.frac_bits;
    if (exp == (1 << f.exp_bits) - 1 || (exp == 0 && frac == 0)) {
        if (sign && (sc & 2) && exp)
            return f.sign_bit | f.inf_bits | f.quiet;
        return out_sign | one;
    }
    if (sign && (sc & 2)) return f.sign_bit | f.inf_bits | f.quiet;
    int e;
    if (exp == 0) {
        e = 1 - f.bias;
        uint64_t fr = frac;
        while (!(fr & (1ull << f.frac_bits))) { fr <<= 1; --e; }
        frac = fr & ((1ull << f.frac_bits) - 1);
    } else e = exp - f.bias;
    int out_exp;
    if (interv == 0) out_exp = f.bias;
    else if (interv == 1) out_exp = (e & 1) ? f.bias - 1 : f.bias;
    else if (interv == 2) out_exp = f.bias - 1;
    else out_exp = (frac & (1ull << (f.frac_bits - 1))) ? f.bias - 1
                                                        : f.bias;
    return out_sign | ((uint64_t)out_exp << f.frac_bits) | frac;
}
uint64_t reduce_bits(uint64_t bits, bool pd, int imm) {
    FpFmt f = fp_fmt(pd);
    int exp = (int)((bits >> f.frac_bits) & ((1ull << f.exp_bits) - 1));
    uint64_t frac = bits & ((1ull << f.frac_bits) - 1);
    if (exp == (1 << f.exp_bits) - 1) return frac ? bits | f.quiet : 0;
    int mode = (imm & 4) ? 0 : imm & 3;
    int m = (imm >> 4) & 0xF;
    FpParts p = fp_parts(bits, pd);
    // r = ROUND(2^m * x) as a signed integer (magnitude + sign)
    Big mag = big_u128(p.mant), r_mag;
    int scaled_exp = p.exp + m;
    if (scaled_exp >= 0) {
        r_mag = big_shl(mag, scaled_exp);
    } else {
        int s = -scaled_exp;
        r_mag = big_shr(mag, s);
        Big rem = big_sub(mag, big_shl(r_mag, s));
        if (!rem.zero() &&
            round_up_mag(p.sign, mode,
                         r_mag.w.empty() ? 0 : r_mag.w[0] & 1,
                         big_cmp(big_shl(rem, 1),
                                 big_shl(big_u128(1), s))))
            r_mag = big_add(r_mag, big_u128(1));
    }
    // exact result x - r * 2^-m, rounded under mode
    return round_sum2_bits(p.sign, mag, p.exp, !p.sign, r_mag, -m,
                           f.exp_bits, f.frac_bits, mode, mode == 1);
}
uint64_t range_bits(uint64_t a_bits, uint64_t b_bits, bool pd, int imm) {
    FpFmt f = fp_fmt(pd);
    uint64_t mag_mask = f.sign_bit - 1;
    auto is_nan = [&](uint64_t b) { return (b & mag_mask) > f.inf_bits; };
    auto is_snan = [&](uint64_t b) { return is_nan(b) && !(b & f.quiet); };
    if (is_snan(a_bits)) return a_bits | f.quiet;
    if (is_snan(b_bits)) return b_bits | f.quiet;
    uint64_t chosen;
    if (is_nan(a_bits) && is_nan(b_bits)) chosen = a_bits;
    else if (is_nan(a_bits)) chosen = b_bits;
    else if (is_nan(b_bits)) chosen = a_bits;
    else {
        uint64_t a_mag = a_bits & mag_mask, b_mag = b_bits & mag_mask;
        int op = imm & 3;
        bool pick_a;
        if (op == 2 || op == 3) {
            if (a_mag != b_mag)
                pick_a = op == 2 ? a_mag < b_mag : a_mag > b_mag;
            else if ((a_bits & f.sign_bit) == (b_bits & f.sign_bit))
                pick_a = true;
            else
                pick_a = op == 2 ? (a_bits & f.sign_bit) != 0
                                 : (a_bits & f.sign_bit) == 0;
        } else {
            auto key = [&](uint64_t b) -> __int128 {
                uint64_t mag = b & mag_mask;
                return (b & f.sign_bit) ? -(__int128)mag - 1
                                        : (__int128)mag;
            };
            pick_a = op == 0 ? key(a_bits) <= key(b_bits)
                             : key(a_bits) >= key(b_bits);
        }
        chosen = pick_a ? a_bits : b_bits;
    }
    int sign_ctl = (imm >> 2) & 3;
    uint64_t sign = sign_ctl == 0 ? a_bits & f.sign_bit
                    : sign_ctl == 1 ? chosen & f.sign_bit
                    : sign_ctl == 2 ? 0
                                    : f.sign_bit;
    return sign | (chosen & mag_mask);
}
int fixup_class(uint64_t bits, bool pd) {
    FpFmt f = fp_fmt(pd);
    bool sign = (bits & f.sign_bit) != 0;
    int exp = (int)((bits >> f.frac_bits) & ((1ull << f.exp_bits) - 1));
    uint64_t frac = bits & ((1ull << f.frac_bits) - 1);
    if (exp == (1 << f.exp_bits) - 1) {
        if (frac) return (frac & f.quiet) ? 0 : 1;
        return sign ? 4 : 5;
    }
    if (exp == 0 && frac == 0) return 2;
    if (!sign && exp == f.bias && frac == 0) return 3;
    return sign ? 6 : 7;
}
uint64_t fixup_action(int action, uint64_t bits, uint64_t dest_bits,
                      bool pd) {
    FpFmt f = fp_fmt(pd);
    uint64_t one = (uint64_t)f.bias << f.frac_bits;
    switch (action) {
        case 0: return dest_bits;
        case 1: return bits;
        case 2: return bits | f.inf_bits | f.quiet;
        case 3: return f.sign_bit | f.inf_bits | f.quiet;
        case 4: return f.sign_bit | f.inf_bits;
        case 5: return f.inf_bits;
        case 6: return (bits & f.sign_bit) | f.inf_bits;
        case 7: return f.sign_bit;
        case 8: return 0;
        case 9: return f.sign_bit | one;
        case 10: return one;
        case 11: return (uint64_t)(f.bias - 1) << f.frac_bits;
        case 12: return pd ? 0x4056800000000000ull : 0x42B40000ull;
        case 13: return pd ? 0x3FF921FB54442D18ull : 0x3FC90FDBull;
        case 14: return f.inf_bits - 1;
        default: return f.sign_bit | (f.inf_bits - 1);
    }
}
uint64_t rcp14_bits(uint64_t bits, bool pd, bool rsqrt) {
    FpFmt f = fp_fmt(pd);
    uint64_t sign = bits & f.sign_bit;
    uint64_t mag = bits & (f.sign_bit - 1);
    if (mag > f.inf_bits) return bits | f.quiet;
    if (rsqrt && sign && mag) return f.sign_bit | f.inf_bits | f.quiet;
    if (mag == 0) return sign | f.inf_bits;
    if (mag == f.inf_bits) return rsqrt ? 0 : sign;
    FpParts p = fp_parts(bits, pd);
    if (!rsqrt)
        return round_rational_bits(p.sign, big_u128(1),
                                   big_u128(p.mant), -p.exp,
                                   f.exp_bits, f.frac_bits, 0, p.sign);
    double val = pd ? f64_of(bits) : (double)f32_of((uint32_t)bits);
    uint64_t cand = pd ? bits_of(1.0 / std::sqrt(val))
                       : bits_of((float)(1.0 / std::sqrt(val)));
    uint64_t best = cand;
    for (int delta : {-2, -1, 1, 2}) {
        int64_t trial = (int64_t)cand + delta;
        if (trial <= 0 || (uint64_t)trial >= f.inf_bits) continue;
        FpParts t = fp_parts((uint64_t)trial, pd);
        FpParts b = fp_parts(best, pd);
        int me = std::min(t.exp, b.exp);
        Big s = big_add(big_shl(big_u128(t.mant), t.exp - me),
                        big_shl(big_u128(b.mant), b.exp - me));
        // mid = s * 2^(me-1); compare val vs 1/mid^2, i.e.
        // val * mid^2 vs 1: mant * s^2 * 2^(exp + 2me - 2) vs 1
        Big prod = big_mul(big_u128(p.mant), big_mul(s, s));
        int e = p.exp + 2 * me - 2;
        int cmp;
        if (e >= 0) cmp = big_cmp(big_shl(prod, e), big_u128(1));
        else cmp = big_cmp(prod, big_shl(big_u128(1), -e));
        if (((uint64_t)trial > best && cmp < 0) ||
            ((uint64_t)trial < best && cmp > 0))
            best = (uint64_t)trial;
    }
    return best;
}

// Binary16 exact arithmetic.  Finite values are decomposed as
// mant * 2^exp with integer mantissa and every operation rounds
// once from the exact integer/rational result (Python Fraction
// path), so results do not depend on host long double width.
// Rounding mode: 0 RNE, 1 toward -inf, 2 toward +inf, 3 toward
// zero.  NaN inputs are quieted and propagated src1-first;
// invalid operations produce QNaN 0x7E00 (Python convention).
bool h_is_nan(uint16_t bits) {
    return (bits & 0x7C00) == 0x7C00 && (bits & 0x03FF) != 0;
}
bool h_is_inf(uint16_t bits) { return (bits & 0x7FFF) == 0x7C00; }
struct HParts {
    bool sign; uint32_t mant; int exp;  // value = mant * 2^exp
};
HParts h_parts(uint16_t bits) {
    int e = (bits >> 10) & 0x1F, frac = bits & 0x3FF;
    if (e == 0) return {(bits & 0x8000) != 0, (uint32_t)frac, -24};
    return {(bits & 0x8000) != 0, (uint32_t)(0x400 | frac), e - 25};
}
double h_to_double(uint16_t bits) {
    // Exact value; NaN canonicalizes to sign|QNaN like Python
    // struct '<e' unpack.
    uint64_t sign = (uint64_t)(bits & 0x8000) << 48;
    int e = (bits >> 10) & 0x1F, frac = bits & 0x3FF;
    if (e == 0x1F)
        return f64_of(sign | (frac ? 0x7FF8000000000000ull
                                    : 0x7FF0000000000000ull));
    if (e == 0) {
        if (!frac) return f64_of(sign);
        int m = frac, ee = -14;
        while (!(m & 0x400)) { m <<= 1; ee -= 1; }
        return f64_of(sign | ((uint64_t)(ee + 1023) << 52) |
                      ((uint64_t)(m & 0x3FF) << 42));
    }
    return f64_of(sign | ((uint64_t)(e - 15 + 1023) << 52) |
                  ((uint64_t)frac << 42));
}
int u128_bitlen(__uint128_t v) {
    int n = 0;
    while (v) { ++n; v >>= 1; }
    return n;
}
// Whether the kept magnitude q increments, given a nonzero dropped
// remainder whose doubled value compares cmp2 (-1/0/1) against one
// kept ulp.
bool h_round_up(uint64_t q, int cmp2, bool sign, int mode) {
    if (mode == 0) return cmp2 > 0 || (cmp2 == 0 && (q & 1));
    if (mode == 1) return sign;        // toward -inf
    if (mode == 2) return !sign;       // toward +inf
    return false;                      // toward zero
}
uint16_t h_overflow_bits(bool sign, int mode) {
    // Directed modes saturate to the largest finite on the side
    // away from the rounding direction (Python).
    if (mode == 3 || (mode == 1 && !sign) || (mode == 2 && sign))
        return (uint16_t)((sign ? 0x8000 : 0) | 0x7BFF);
    return (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
}
// Round exact sign * mant * 2^exp once to binary16.
uint16_t h_round_exact(bool sign, __uint128_t mant, int exp,
                       bool neg_zero, int mode = 0) {
    if (mant == 0) return neg_zero ? 0x8000 : 0;
    int bl = u128_bitlen(mant);
    int e = bl - 1 + exp;              // floor(log2(value))
    if (e > 15) return h_overflow_bits(sign, mode);
    uint64_t q;
    if (e >= -14) {
        int s = bl - 11;               // drop to 11 significand bits
        if (s <= 0) {
            q = (uint64_t)(mant << (-s));
        } else {
            q = (uint64_t)(mant >> s);
            __uint128_t r = mant & (((__uint128_t)1 << s) - 1);
            if (r) {
                __uint128_t twice = r << 1, den = (__uint128_t)1 << s;
                int cmp2 = twice > den ? 1 : twice == den ? 0 : -1;
                if (h_round_up(q, cmp2, sign, mode)) {
                    q += 1;
                    if (q >> 11) {
                        q >>= 1;
                        if (++e > 15)
                            return h_overflow_bits(sign, mode);
                    }
                }
            }
        }
        return (uint16_t)((sign ? 0x8000 : 0) | ((e + 15) << 10) |
                          (q & 0x3FF));
    }
    // subnormal / underflow: ulp is 2^-24
    int s = -(exp + 24);               // mant >> s, with remainder
    if (s <= 0) {
        q = (uint64_t)(mant << (-s));
    } else if (s >= 127) {
        q = 0;                         // remainder far below half ulp
        if (h_round_up(q, -1, sign, mode)) q = 1;
    } else {
        q = (uint64_t)(mant >> s);
        __uint128_t r = mant & (((__uint128_t)1 << s) - 1);
        if (r) {
            __uint128_t twice = r << 1, den = (__uint128_t)1 << s;
            int cmp2 = twice > den ? 1 : twice == den ? 0 : -1;
            if (h_round_up(q, cmp2, sign, mode)) q += 1;
        }
    }
    return (uint16_t)((sign ? 0x8000 : 0) | q);
}
// Round exact sign * (num/den) * 2^exp once to binary16.
uint16_t h_round_rational(bool sign, __uint128_t num, __uint128_t den,
                          int exp, bool neg_zero, int mode = 0) {
    if (num == 0) return neg_zero ? 0x8000 : 0;
    int e = u128_bitlen(num) - u128_bitlen(den) + exp;
    // adjust: value in [2^e, 2^(e+1))?
    auto ge_pow2 = [&](int ee) {       // num/den*2^exp >= 2^ee ?
        int t = exp - ee;
        if (t >= 0) return (num << t) >= den;
        return num >= (den << (-t));
    };
    while (!ge_pow2(e)) --e;
    while (ge_pow2(e + 1)) ++e;
    if (e > 15) return h_overflow_bits(sign, mode);
    int ulp_exp = e >= -14 ? e - 10 : -24;
    int t = exp - ulp_exp;
    __uint128_t n2 = num, d2 = den;
    if (t >= 0) n2 <<= t; else d2 <<= (-t);
    uint64_t q = (uint64_t)(n2 / d2);
    __uint128_t r = n2 % d2;
    if (r) {
        __uint128_t twice = r << 1;
        int cmp2 = twice > d2 ? 1 : twice == d2 ? 0 : -1;
        if (h_round_up(q, cmp2, sign, mode)) {
            q += 1;
            if (e >= -14 && (q >> 11)) {
                q >>= 1;
                if (++e > 15)
                    return h_overflow_bits(sign, mode);
            }
        }
    }
    if (e >= -14)
        return (uint16_t)((sign ? 0x8000 : 0) | ((e + 15) << 10) |
                          (q & 0x3FF));
    return (uint16_t)((sign ? 0x8000 : 0) | q);
}
uint16_t h_from_f64_bits(uint64_t fb, int mode = 0) {
    bool sign = (fb >> 63) != 0;
    int e = (int)((fb >> 52) & 0x7FF);
    uint64_t frac = fb & ((1ull << 52) - 1);
    if (e == 0x7FF)
        return frac ? 0x7E00 : (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
    if (e == 0)
        return h_round_exact(sign, frac, -1074, sign, mode);
    return h_round_exact(sign, frac | (1ull << 52), e - 1023 - 52,
                         sign, mode);
}
uint16_t h_from_f32_bits(uint32_t fb, int mode = 0) {
    bool sign = (fb >> 31) != 0;
    int e = (int)((fb >> 23) & 0xFF);
    uint32_t frac = fb & 0x7FFFFF;
    if (e == 0xFF)
        return frac ? 0x7E00 : (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
    if (e == 0)
        return h_round_exact(sign, frac, -149, sign, mode);
    return h_round_exact(sign, frac | (1u << 23), e - 127 - 23,
                         sign, mode);
}
uint16_t h_from_i64(int64_t v, int mode = 0) {
    bool sign = v < 0;
    uint64_t m = sign ? (uint64_t)(-(v + 1)) + 1 : (uint64_t)v;
    return h_round_exact(sign, m, 0, false, mode);
}
uint16_t h_from_u64(uint64_t v, int mode = 0) {
    return h_round_exact(false, v, 0, false, mode);
}
// Compare m1*2^e1 vs m2*2^e2 (magnitudes, m > 0): -1/0/1.
int cmp_exact(__uint128_t m1, int e1, __uint128_t m2, int e2) {
    int b1 = u128_bitlen(m1) + e1, b2 = u128_bitlen(m2) + e2;
    if (b1 != b2) return b1 > b2 ? 1 : -1;
    int s = e1 - e2;
    __uint128_t a = m1, b = m2;
    if (s > 0) a <<= s; else b <<= (-s);
    return a > b ? 1 : a < b ? -1 : 0;
}
// op: 0 add, 1 sub, 2 mul, 3 div, 4 min, 5 max (Python _h_arith).
uint16_t h_arith(int op, uint16_t a_bits, uint16_t b_bits,
                 int mode = 0) {
    if (h_is_nan(a_bits)) return (uint16_t)(a_bits | 0x0200);
    if (h_is_nan(b_bits)) return (uint16_t)(b_bits | 0x0200);
    HParts a = h_parts(a_bits), b = h_parts(b_bits);
    bool a_inf = h_is_inf(a_bits), b_inf = h_is_inf(b_bits);
    if (op == 4 || op == 5) {
        double av = h_to_double(a_bits), bv = h_to_double(b_bits);
        if (av == bv) return b_bits;   // equal (incl. +/-0): src2
        bool pick_a = op == 4 ? av < bv : av > bv;
        return pick_a ? a_bits : b_bits;
    }
    if (op == 0 || op == 1) {
        bool b_sign = b.sign != (op == 1);
        if (a_inf || b_inf) {
            if (a_inf && b_inf && a.sign != b_sign) return 0x7E00;
            return a_inf ? a_bits
                         : (uint16_t)(b_bits ^ (op == 1 ? 0x8000 : 0));
        }
        int e = std::min(a.exp, b.exp);
        __int128 m = (__int128)(a.sign ? -(__int128)a.mant
                                        : (__int128)a.mant) << (a.exp - e);
        m += (__int128)(b_sign ? -(__int128)b.mant
                               : (__int128)b.mant) << (b.exp - e);
        if (m == 0) {
            bool neg_zero = (a.sign && b_sign) ||
                            (mode == 1 && a.sign != b_sign);
            return neg_zero ? 0x8000 : 0;
        }
        return h_round_exact(m < 0, m < 0 ? (__uint128_t)(-m)
                                          : (__uint128_t)m,
                             e, false, mode);
    }
    bool sign = a.sign != b.sign;
    if (op == 2) {
        if (a_inf || b_inf) {
            if (a.mant == 0 || b.mant == 0) return 0x7E00;
            return (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
        }
        return h_round_exact(sign, (__uint128_t)a.mant * b.mant,
                             a.exp + b.exp, sign, mode);
    }
    // div
    if (a_inf && b_inf) return 0x7E00;
    if (a_inf) return (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
    if (b_inf) return sign ? 0x8000 : 0;
    if (b.mant == 0)
        return a.mant == 0 ? 0x7E00
                           : (uint16_t)((sign ? 0x8000 : 0) | 0x7C00);
    return h_round_rational(sign, a.mant, b.mant, a.exp - b.exp,
                            sign, mode);
}
// op: 0 sqrt, 1 rcp, 2 rsqrt, 3 getexp (Python _h_unary; rcp/rsqrt
// exact-rounded, not the hardware approximation).
uint16_t h_unary(int op, uint16_t a_bits, int mode = 0) {
    if (h_is_nan(a_bits)) return (uint16_t)(a_bits | 0x0200);
    HParts a = h_parts(a_bits);
    bool inf = h_is_inf(a_bits);
    if (op == 0) {                     // sqrt
        if (a.sign && a.mant) return 0x7E00;
        if (a.mant == 0 || inf) return a_bits;
        uint16_t cand = h_from_f64_bits(
            bits_of(std::sqrt(h_to_double(a_bits))));
        int best = -1;
        for (int delta = -3; delta <= 3; ++delta) {
            int trial = (int)cand + delta;
            if (trial <= 0 || trial >= 0x7C00) continue;
            HParts tv = h_parts((uint16_t)trial);
            // compare trial^2 against a exactly
            int sq_cmp = cmp_exact((__uint128_t)tv.mant * tv.mant,
                                   2 * tv.exp, a.mant, a.exp);
            if (mode == 1 || mode == 3) {     // largest <= sqrt
                if (sq_cmp <= 0 && trial > best) best = trial;
                continue;
            }
            if (mode == 2) {                  // smallest >= sqrt
                if (sq_cmp >= 0 && (best < 0 || trial < best))
                    best = trial;
                continue;
            }
            if (best < 0) {
                best = trial;
                continue;
            }
            HParts bv = h_parts((uint16_t)best);
            int e = std::min(tv.exp, bv.exp);
            __uint128_t s = ((__uint128_t)tv.mant << (tv.exp - e)) +
                            ((__uint128_t)bv.mant << (bv.exp - e));
            // mid2 = ((tv+bv)/2)^2 = s^2 * 2^(2e-2); compare a
            int cmp = cmp_exact(a.mant, a.exp, s * s, 2 * e - 2);
            if ((trial > best && cmp > 0) ||
                (trial < best && cmp < 0) ||
                (cmp == 0 && !(trial & 1) && (best & 1)))
                best = trial;
        }
        return (uint16_t)best;
    }
    if (op == 1) {                     // rcp
        if (a.mant == 0)
            return (uint16_t)((a.sign ? 0x8000 : 0) | 0x7C00);
        if (inf) return a.sign ? 0x8000 : 0;
        return h_round_rational(a.sign, 1, a.mant, -a.exp, a.sign);
    }
    if (op == 2) {                     // rsqrt
        if (a.sign && a.mant) return 0x7E00;
        if (a.mant == 0)
            return (uint16_t)((a.sign ? 0x8000 : 0) | 0x7C00);
        if (inf) return 0;
        uint16_t cand = h_from_f64_bits(bits_of(
            1.0 / std::sqrt(h_to_double(a_bits))));
        uint16_t best = cand;
        for (int delta : {-2, -1, 1, 2}) {
            int trial = (int)cand + delta;
            if (trial <= 0 || trial >= 0x7C00) continue;
            HParts tv = h_parts((uint16_t)trial);
            HParts bv = h_parts(best);
            int e = std::min(tv.exp, bv.exp);
            __uint128_t s = ((__uint128_t)tv.mant << (tv.exp - e)) +
                            ((__uint128_t)bv.mant << (bv.exp - e));
            // threshold = 1/mid^2; a vs threshold <=>
            // a * s^2 * 2^(2e-2) vs 1
            int cmp = cmp_exact((__uint128_t)a.mant * s * s,
                                a.exp + 2 * e - 2, 1, 0);
            if ((trial > best && cmp < 0) ||
                (trial < best && cmp > 0))
                best = (uint16_t)trial;
        }
        return best;
    }
    // getexp
    if (inf) return 0x7C00;
    if (a.mant == 0) return 0xFC00;
    int e = u128_bitlen(a.mant) - 1 + a.exp;
    return h_from_i64(e);
}
uint16_t h_fma(uint16_t a_bits, uint16_t b_bits, uint16_t c_bits,
               bool negate_prod = false, bool subtract = false,
               int mode = 0) {
    if (h_is_nan(a_bits)) return (uint16_t)(a_bits | 0x0200);
    if (h_is_nan(b_bits)) return (uint16_t)(b_bits | 0x0200);
    if (h_is_nan(c_bits)) return (uint16_t)(c_bits | 0x0200);
    HParts a = h_parts(a_bits), b = h_parts(b_bits), c = h_parts(c_bits);
    bool prod_sign = (a.sign != b.sign) != negate_prod;
    bool add_sign = c.sign != subtract;
    if (h_is_inf(a_bits) || h_is_inf(b_bits)) {
        if (a.mant == 0 || b.mant == 0) return 0x7E00;
        if (h_is_inf(c_bits) && add_sign != prod_sign) return 0x7E00;
        return (uint16_t)((prod_sign ? 0x8000 : 0) | 0x7C00);
    }
    if (h_is_inf(c_bits))
        return (uint16_t)((c_bits ^ (subtract ? 0x8000 : 0)) & 0xFFFF);
    __uint128_t prod = (__uint128_t)a.mant * b.mant;
    int prod_exp = a.exp + b.exp;
    int e = std::min(prod_exp, c.exp);
    __int128 m = (__int128)(prod_sign ? -(__int128)prod
                                      : (__int128)prod) << (prod_exp - e);
    m += (__int128)(add_sign ? -(__int128)c.mant
                             : (__int128)c.mant) << (c.exp - e);
    if (m == 0) {
        bool neg_zero = (prod_sign && add_sign) ||
                        (mode == 1 && prod_sign != add_sign);
        return neg_zero ? 0x8000 : 0;
    }
    return h_round_exact(m < 0, m < 0 ? (__uint128_t)(-m)
                                      : (__uint128_t)m,
                         e, false, mode);
}
uint16_t h_getmant(uint16_t bits, int imm) {
    if (h_is_nan(bits)) return (uint16_t)(bits | 0x0200);
    int sign = bits & 0x8000;
    int exp = (bits >> 10) & 0x1F, frac = bits & 0x3FF;
    int sc = (imm >> 2) & 3, interv = imm & 3;
    int out_sign = (sc & 1) ? 0 : sign;
    if (exp == 0x1F || (exp == 0 && frac == 0)) {
        if (sign && (sc & 2) && exp == 0x1F) return 0x7E00;
        return (uint16_t)(out_sign | 0x3C00);   // +/-1.0
    }
    if (sign && (sc & 2)) return 0x7E00;
    int e;
    if (exp == 0) {
        e = -14;
        int f = frac;
        while (!(f & 0x400)) { f <<= 1; e -= 1; }
        frac = f & 0x3FF;
    } else {
        e = exp - 15;
    }
    int out_exp = interv == 0 ? 15
                  : interv == 1 ? (e & 1 ? 14 : 15)
                  : interv == 2 ? 14
                                : (frac & 0x200 ? 14 : 15);
    return (uint16_t)(out_sign | (out_exp << 10) | frac);
}
uint16_t h_reduce(uint16_t bits, int imm) {
    if (h_is_nan(bits)) return (uint16_t)(bits | 0x0200);
    if (h_is_inf(bits)) return 0;      // +/-inf -> +0
    int mode = (imm & 4) ? 0 : imm & 3;
    int m = (imm >> 4) & 0xF;
    HParts a = h_parts(bits);
    // r = round_mode(x * 2^m) as a signed integer; x*2^m =
    // mant * 2^(exp+m).  exact = x - r*2^-m, computed exactly.
    int shift = a.exp + m;
    __int128 r;
    if (a.mant == 0) {
        r = 0;
    } else if (shift >= 0) {
        r = (__int128)a.mant << shift;
        if (a.sign) r = -r;
    } else {
        int s = -shift;
        uint64_t q = s >= 32 ? 0 : a.mant >> s;
        uint64_t rem = s >= 32 ? a.mant
                               : a.mant & ((1ull << s) - 1);
        bool up = false;
        if (rem) {
            if (mode == 0) {
                uint64_t half = 1ull << (s - 1);
                up = rem > half || (rem == half && (q & 1));
            } else if (mode == 1) up = a.sign;
            else if (mode == 2) up = !a.sign;
        }
        r = (__int128)(q + (up ? 1 : 0));
        if (a.sign) r = -r;
    }
    // exact = mant*2^exp - r*2^-m; common exponent min(exp, -m)
    int e = std::min(a.exp, -m);
    __int128 exact = (__int128)(a.sign ? -(__int128)a.mant
                                       : (__int128)a.mant) << (a.exp - e);
    exact -= r << (-m - e);
    return h_round_exact(exact < 0,
                         exact < 0 ? (__uint128_t)(-exact)
                                   : (__uint128_t)exact,
                         e, mode == 1, mode);
}
// One complex pair (a+bi)*(c+di) or times conjugate (c-di),
// optionally accumulated; rounding at each FMA boundary, multiply
// form's first step is a plain product (Python _h_complex_pair).
void h_complex_pair(uint16_t a, uint16_t b, uint16_t c, uint16_t d,
                    uint16_t acc_re, uint16_t acc_im, bool conjugate,
                    bool accumulate, uint16_t& re, uint16_t& im,
                    int mode = 0) {
    uint16_t tmp_re = accumulate ? h_fma(a, c, acc_re, false, false,
                                         mode)
                                 : h_arith(2, a, c, mode);
    uint16_t tmp_im = accumulate ? h_fma(b, c, acc_im, false, false,
                                         mode)
                                 : h_arith(2, b, c, mode);
    if (conjugate) {
        re = h_fma(b, d, tmp_re, false, false, mode);
        im = h_fma(a, d, tmp_im, true, false, mode);
    } else {
        re = h_fma(b, d, tmp_re, true, false, mode);
        im = h_fma(a, d, tmp_im, false, false, mode);
    }
}
uint16_t h_scalef(uint16_t a_bits, uint16_t b_bits,
                  int mode = 0) {
    if (h_is_nan(a_bits)) return (uint16_t)(a_bits | 0x0200);
    if (h_is_nan(b_bits)) return (uint16_t)(b_bits | 0x0200);
    HParts a = h_parts(a_bits), b = h_parts(b_bits);
    if (h_is_inf(a_bits) || a.mant == 0) return a_bits;
    if (h_is_inf(b_bits)) {
        if (!b.sign)
            return (uint16_t)((a_bits & 0x8000) | 0x7C00);
        return (uint16_t)(a_bits & 0x8000);
    }
    int64_t exp_floor;
    if (b.mant == 0) exp_floor = 0;
    else if (b.exp >= 0) {
        exp_floor = (int64_t)b.mant << b.exp;
        if (b.sign) exp_floor = -exp_floor;
    } else {
        int s = -b.exp;
        uint64_t q = s >= 32 ? 0 : b.mant >> s;
        uint64_t rem = s >= 32 ? b.mant : b.mant & ((1ull << s) - 1);
        exp_floor = b.sign ? -(int64_t)(q + (rem ? 1 : 0))
                           : (int64_t)q;
    }
    return h_round_exact(a.sign, a.mant,
                         a.exp + (int)exp_floor, a.sign, mode);
}
uint16_t h_rndscale(uint16_t bits, int mode, int frac_bits) {
    if (h_is_nan(bits)) return (uint16_t)(bits | 0x0200);
    HParts a = h_parts(bits);
    if (h_is_inf(bits) || a.mant == 0) return bits;
    // r = round_mode(x * 2^frac_bits); result r * 2^-frac_bits
    int shift = a.exp + frac_bits;
    __int128 r;
    if (shift >= 0) {
        r = (__int128)a.mant << shift;
        if (a.sign) r = -r;
    } else {
        int s = -shift;
        uint64_t q = s >= 32 ? 0 : a.mant >> s;
        uint64_t rem = s >= 32 ? a.mant
                               : a.mant & ((1ull << s) - 1);
        bool up = false;
        if (rem) {
            if (mode == 0) {
                uint64_t half = 1ull << (s - 1);
                up = rem > half || (rem == half && (q & 1));
            } else if (mode == 1) up = a.sign;
            else if (mode == 2) up = !a.sign;
        }
        r = (__int128)(q + (up ? 1 : 0));
        if (a.sign) r = -r;
    }
    return h_round_exact(r < 0, r < 0 ? (__uint128_t)(-r)
                                      : (__uint128_t)r,
                         -frac_bits, a.sign);
}
// AVX10.2 VMINMAX one lane (mirror of Python _minmax_bits):
// imm8[1:0] minimum/maximum/minimumMagnitude/maximumMagnitude,
// imm8[4] NaN-propagating (0) vs minimumNumber (1), imm8[3:2]
// sign control.  -0 < +0; equal magnitudes tie-break by the
// ordinary minimum/maximum.  Caller rejects imm8[7:5] != 0.
uint64_t minmax_bits(uint64_t a, uint64_t b, uint64_t sign_bit,
                     uint64_t inf_bits, uint64_t quiet, int imm) {
    uint64_t mag_mask = sign_bit - 1;
    auto is_nan = [&](uint64_t v) { return (v & mag_mask) > inf_bits; };
    auto is_snan = [&](uint64_t v) { return is_nan(v) && !(v & quiet); };
    if (is_snan(a)) return a | quiet;
    if (is_snan(b)) return b | quiet;
    uint64_t chosen;
    if (is_nan(a) || is_nan(b)) {
        if (!(imm & 0x10)) return (is_nan(a) ? a : b) | quiet;
        if (is_nan(a) && is_nan(b)) return a | quiet;
        chosen = is_nan(a) ? b : a;
    } else {
        uint64_t a_mag = a & mag_mask, b_mag = b & mag_mask;
        int op = imm & 3;
        bool pick_a;
        if (op >= 2) {                // magnitude compare
            if (a_mag != b_mag)
                pick_a = op == 2 ? a_mag < b_mag : a_mag > b_mag;
            else if ((a & sign_bit) == (b & sign_bit))
                pick_a = true;
            else
                pick_a = op == 2 ? (a & sign_bit) != 0
                                 : (a & sign_bit) == 0;
        } else {                      // value compare, -0 < +0
            auto key = [&](uint64_t v) -> __int128 {
                uint64_t mag = v & mag_mask;
                return (v & sign_bit) ? -(__int128)mag - 1
                                      : (__int128)mag;
            };
            pick_a = op == 0 ? key(a) <= key(b) : key(a) >= key(b);
        }
        chosen = pick_a ? a : b;
    }
    uint64_t sign;
    switch ((imm >> 2) & 3) {
        case 0: sign = is_nan(a) ? chosen & sign_bit : a & sign_bit; break;
        case 1: sign = chosen & sign_bit; break;
        case 2: sign = 0; break;
        default: sign = sign_bit; break;
    }
    return sign | (chosen & mag_mask);
}
// Scalar (128-bit dest) EVEX forms, for RN-SAE width and LL
// validation (Python _evex_is_scalar).  FMA scalar ops have an
// odd low nibble.
bool evex_is_scalar_form(int map, int op, int pp, bool u_bit) {
    if (map == 0x38 && op >= 0x96 && op <= 0xBF && (op & 0x0F) >= 0x6) {
        int k = op & 0x0F;
        return k == 0x9 || k == 0xB || k == 0xD || k == 0xF;
    }
    if (u_bit) {
        if (map == 0x0F)
            return (pp == 2 && (op == 0x10 || op == 0x11 || op == 0x2A ||
                                op == 0x2C || op == 0x2D || op == 0x51 ||
                                op == 0x58 || op == 0x59 || op == 0x5A ||
                                op == 0x5C || op == 0x5D || op == 0x5E ||
                                op == 0x5F || op == 0x7B || op == 0xC2)) ||
                   op == 0x2E || op == 0x2F || op == 0x6E || op == 0x7E ||
                   (op == 0x1D && pp == 0) || (op == 0x5A && pp == 3) ||
                   ((op == 0x78 || op == 0x79) && pp == 2);
        if (map == 0x38)
            return op == 0x4D || op == 0x4F || op == 0x43 ||
                   op == 0x2D || (op == 0x13 && pp == 0) ||
                   ((op == 0x57 || op == 0xD7) && (pp == 2 || pp == 3));
        return op == 0x0A || op == 0x27 || op == 0x53 || op == 0x57 ||
               op == 0x67;
    }
    if (map == 0x3A)
        return op == 0x0A || op == 0x27 || op == 0x51 || op == 0x53 ||
               op == 0x55 || op == 0x57 || op == 0x67 ||
               (op == 0xC2 && pp == 2);
    if (map == 0x38 && pp == 1)
        return op == 0x2D || op == 0x43 || op == 0x4D || op == 0x4F;
    return map == 0x0F && (pp == 2 || pp == 3) &&
           (op == 0x10 || op == 0x11 || op == 0x2A || op == 0x2C ||
            op == 0x2D || op == 0x51 || op == 0x52 || op == 0x53 ||
            op == 0x58 || op == 0x59 || op == 0x5A || op == 0x5C ||
            op == 0x5D || op == 0x5E || op == 0x5F || op == 0xC2);
}
// Forms with EVEX rounding control ({rd/ru/rz-sae}) among the
// implemented subset; mirror of Python _evex_er_allowed
// (assembler-verified).  Exact widening converts whose LL is the
// dest length (vcvtdq2pd/vcvtudq2pd) and truncating converts
// cannot carry directed rounding.
bool evex_er_allowed(int map, int op, int pp, int w, bool u) {
    if (u) {                          // AVX512-FP16
        if (map == 0x0F) {
            if ((op == 0x51 || op == 0x58 || op == 0x59 ||
                 op == 0x5C || op == 0x5E) &&
                (pp == 0 || pp == 2) && !w)
                return true;          // arith/sqrt ph+sh
            // vcvtsi2sh/vcvtusi2sh take neither ER nor {sae}
            if (op == 0x2D && pp == 2) return true;   // vcvtsh2si
            if (op == 0x79 && pp == 2) return true;   // vcvtsh2usi
            if (op == 0x1D && pp == 0 && !w) return true;
            if (op == 0x5A && pp == 3 && w) return true;
            if (op == 0x1D && pp == 1 && !w) return true;
            if (op == 0x5A && pp == 1 && w) return true;
            if (op == 0x5B && pp == 0) return true;   // qq/dq2ph
            if (op == 0x5B && pp == 1 && !w) return true;
            if (op == 0x7A && pp == 3) return true;   // uqq/udq2ph
            if (op == 0x79 && (pp == 0 || pp == 1) && !w)
                return true;          // ph2udq/ph2uqq
            if (op == 0x7B && pp == 1 && !w) return true;  // ph2qq
            if (op == 0x7D && !w) return true;  // ph2(u)w/(u)w2ph
            return false;
        }
        if (map == 0x38) {
            if ((pp == 2 || pp == 3) &&
                (op == 0x56 || op == 0x57 || op == 0xD6 ||
                 op == 0xD7) && !w)
                return true;          // complex FMA/mul
            if (pp == 1 && op >= 0x96 && op <= 0xBF &&
                (op & 0x0F) >= 0x6 && !w)
                return true;          // FMA ph/sh
            if ((op == 0x2C || op == 0x2D) && pp == 1 && !w)
                return true;          // vscalefph/sh
            return false;
        }
        return false;
    }
    if (map == 0x0F) {
        if (op == 0x51 || op == 0x58 || op == 0x59 || op == 0x5C ||
            op == 0x5E)
            return true;              // arith/sqrt ps/pd/ss/sd
        if (op == 0x5A && pp == 3) return true;       // vcvtsd2ss
        if (op == 0x5A && pp == 1) return true;       // vcvtpd2ps
        if (op == 0xE6 && pp == 3 && w) return true;  // vcvtpd2dq
        if (op == 0xE6 && pp == 2 && w) return true;  // vcvtqq2pd
        if (op == 0x5B && pp == 0) return true;  // dq2ps/qq2ps
        if (op == 0x5B && pp == 1 && !w) return true; // vcvtps2dq
        if (op == 0x7A && (pp == 3 || (pp == 2 && w)))
            return true;              // udq2ps/uqq2ps/uqq2pd
        if (op == 0x79 && (pp == 0 || pp == 1))
            return true;              // ps/pd2udq, ps/pd2uqq
        if (op == 0x7B && pp == 1) return true;  // ps2qq/pd2qq
        if (op == 0x2D && (pp == 2 || pp == 3)) return true;
        if (op == 0x79 && (pp == 2 || pp == 3)) return true;
        return false;                 // vcvtss/sd2usi
    }
    if (map == 0x38) {
        if (pp == 1 && op >= 0x96 && op <= 0xBF &&
            (op & 0x0F) >= 0x6)
            return true;              // FMA ps/pd/ss/sd
        if ((op == 0x2C || op == 0x2D) && pp == 1) return true;
        return false;                 // vscalefps/pd/ss/sd
    }
    return false;
}
// Forms accepting LL == 0 with b == 1: {rn-sae} on the
// rounding-control forms above, plain {sae} on the sae-only
// forms below (mirror of Python _evex_sae_allowed,
// assembler-verified).  Everything else is #UD on hardware.
bool evex_sae_allowed(int map, int op, int pp, int w, bool u) {
    if (evex_er_allowed(map, op, pp, w, u)) return true;
    if (u) {                          // AVX512-FP16
        if (map == 0x0F) {
            if ((op == 0x5D || op == 0x5F) &&
                (pp == 0 || pp == 2) && !w)
                return true;          // vmin/maxph/sh
            if ((op == 0x2E || op == 0x2F) && pp == 0 && !w)
                return true;          // v(u)comish
            if (op == 0x5A && (pp == 0 || pp == 2) && !w)
                return true;          // vcvtph2pd/vcvtsh2sd
            if (op == 0x5B && pp == 2 && !w) return true;
            if (op == 0x7A && pp == 1 && !w) return true;
            if (op == 0x78 && (pp == 0 || pp == 1) && !w)
                return true;          // vcvttph2udq/uqq
            if (op == 0x7C && (pp == 0 || pp == 1) && !w)
                return true;          // vcvttph2(u)w
            if (op == 0x2C && pp == 2) return true;  // ttsh2si
            if (op == 0x78 && pp == 2) return true;  // ttsh2usi
            return false;
        }
        if (map == 0x38) {
            if ((op == 0x42 || op == 0x43) && pp == 1 && !w)
                return true;          // vgetexpph/sh
            if (op == 0x13 && (pp == 0 || pp == 1) && !w)
                return true;          // vcvtph2psx/vcvtsh2ss
            return false;
        }
        return false;
    }
    if (map == 0x0F) {
        if (op == 0x5D || op == 0x5F) return true;  // vmin/max
        if ((op == 0x2E || op == 0x2F) && (pp == 0 || pp == 1))
            return true;              // v(u)comiss/sd
        if (op == 0x5A && (pp == 0 || pp == 2))
            return true;              // vcvtps2pd/vcvtss2sd
        if (op == 0x5B && pp == 2 && !w) return true;  // tps2dq
        if (op == 0xE6 && pp == 1 && w) return true;   // tpd2dq
        if (op == 0x78 && (pp == 0 || pp == 1))
            return true;              // tps/pd2udq, tps/pd2uqq
        if (op == 0x7A && pp == 1) return true;  // tps2qq/tpd2qq
        if (op == 0x2C && (pp == 2 || pp == 3)) return true;
        if (op == 0x78 && (pp == 2 || pp == 3)) return true;
        return false;                 // vcvttss/sd2usi
    }
    if (map == 0x38) {
        if ((op == 0x42 || op == 0x43) && pp == 1) return true;
        return false;                 // vgetexpps/pd/ss/sd
    }
    if (map == 0x3A && pp == 1)
        return op == 0x26 || op == 0x27 || op == 0x50 || op == 0x51 ||
               op == 0x52 || op == 0x53 || op == 0x54 || op == 0x55 ||
               op == 0x56 || op == 0x57;
    if (map == 0x3A && pp == 0 && !w && (op == 0x52 || op == 0x53))
        return true;                  // vminmaxph/sh {sae}
    return false;  // vgetmant/vrange/minmax/fixup/reduce {sae}
}
}  // namespace

Vec256 X86::vec_src(const Rm& rm, int bytes) const {
    Vec256 v;
    if (rm.is_reg) {
        v = ymm[rm.where];
        for (int i = bytes; i < 32; ++i)
            reinterpret_cast<uint8_t*>(v.w)[i] = 0;
    } else {
        read(rm.where, reinterpret_cast<uint8_t*>(v.w), bytes);
    }
    return v;
}
void X86::vec_set_dest(int idx, const Vec256& v, bool vex, bool L) {
    if (L) { ymm[idx] = v; return; }
    if (vex) {  // VEX.128 zeroes upper
        ymm[idx] = Vec256{};
        ymm[idx].w[0] = v.w[0]; ymm[idx].w[1] = v.w[1];
    } else {    // legacy SSE preserves upper (Python semantics)
        ymm[idx].w[0] = v.w[0]; ymm[idx].w[1] = v.w[1];
    }
}

bool X86::exec_sse(int op, const VecCtx& c) {
    int prefix = c.prefix;
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;  // bytes
    if (op == 0x77) {  // emms / vzeroupper / vzeroall (no ModRM)
        if (vex) {
            for (int i = 0; i < 16; ++i) {
                if (L) { ymm[i] = Vec256{}; zmm[i] = Vec512{}; }
                else {
                    ymm[i].w[2] = 0; ymm[i].w[3] = 0;
                    for (int j = 2; j < 8; ++j) zmm[i].w[j] = 0;
                }
            }
        }
        return true;
    }
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1, b_bit = c.rex & 1;
    int imm_len = (op == 0x70 || op == 0x71 || op == 0x72 ||
                   op == 0x73 || op == 0xC2 || op == 0xC4 ||
                   op == 0xC5 || op == 0xC6 ||
                   (!vex && (op == 0xA4 || op == 0xAC || op == 0xBA)))
                      ? 1 : 0;
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32,
                         imm_len);
    int dst = rm.reg;
    int src1 = vex ? c.vvvv : dst;
    auto A = [&]() { return vec_src(Rm{0, true, (uint64_t)src1}, width); };
    auto B = [&](int bytes = -1) { return vec_src(rm, bytes < 0 ? width : bytes); };
    auto setD = [&](const Vec256& v) { vec_set_dest(dst, v, vex, L); };
    auto setRm = [&](const Vec256& v, int bytes) {
        if (rm.is_reg) {
            if (bytes == 32) ymm[rm.where] = v;
            else if (vex) { ymm[rm.where] = Vec256{}; ymm[rm.where].w[0] = v.w[0]; ymm[rm.where].w[1] = v.w[1]; }
            else { ymm[rm.where].w[0] = v.w[0]; ymm[rm.where].w[1] = v.w[1]; }
            if (bytes == 8) { ymm[rm.where].w[1] = vex ? 0 : ymm[rm.where].w[1]; }
        } else write_int(rm.where, v.w[0], bytes < 8 ? bytes : 8),
               bytes > 8 ? (write_int(rm.where + 8, v.w[1], 8),
                            bytes > 16 ? (write_int(rm.where + 16, v.w[2], 8),
                                          write_int(rm.where + 24, v.w[3], 8), 0) : 0) : 0;
    };
    bool pd = prefix == 0x66;
    // ---- moves ----
    if (op == 0x10 || op == 0x11 || op == 0x28 || op == 0x29 ||
        op == 0x6F || op == 0x7F || op == 0x2B || op == 0xE7) {
        if ((op == 0x28 || op == 0x29) && (prefix == 0xF2 || prefix == 0xF3)) return false;
        if ((op == 0x6F || op == 0x7F) && prefix == 0xF2) return false;
        bool scalar = (op == 0x10 || op == 0x11) && (prefix == 0xF2 || prefix == 0xF3);
        bool mmx64 = (op == 0x6F || op == 0x7F || op == 0xE7) && prefix == 0 && !vex;
        bool load = op == 0x10 || op == 0x28 || op == 0x6F;
        if (scalar) {
            bool ispd = prefix == 0xF2;
            int size = ispd ? 8 : 4;
            if (load) {
                if (rm.is_reg) {
                    Vec256 r = A();
                    set_lane(r, 0, size, lane(ymm[rm.where], 0, size));
                    vec_set_dest(dst, r, vex, false);
                } else {
                    Vec256 r;
                    r.w[0] = read_int(rm.where, size);
                    vec_set_dest(dst, r, vex, false);
                }
            } else {
                uint64_t low = lane(ymm[dst], 0, size);
                if (rm.is_reg) {
                    Vec256 base = vex ? A() : ymm[rm.where];
                    set_lane(base, 0, size, low);
                    // store-to-reg merge (Python _sse_set_rm 128)
                    if (vex) { ymm[rm.where] = Vec256{}; ymm[rm.where].w[0] = base.w[0]; ymm[rm.where].w[1] = base.w[1]; }
                    else { ymm[rm.where].w[0] = base.w[0]; ymm[rm.where].w[1] = base.w[1]; }
                } else write_int(rm.where, low, size);
            }
            return true;
        }
        int w = mmx64 ? 8 : width;
        if (load) {
            Vec256 v = B(w);
            if (w == 8) { ymm[dst].w[0] = v.w[0]; if (vex) ymm[dst].w[1] = ymm[dst].w[2] = ymm[dst].w[3] = 0; }
            else setD(v);
        } else {
            Vec256 v = ymm[dst];
            setRm(v, w);
        }
        return true;
    }
    if (op == 0x12 || op == 0x13 || op == 0x16 || op == 0x17) {
        if (prefix == 0xF3 && (op == 0x12 || op == 0x16)) {  // movsldup/shdup
            Vec256 b = B(), r;
            for (int i = 0; i < width / 4; ++i)
                set_lane(r, i, 4, lane(b, (i & ~1) + (op == 0x16 ? 1 : 0), 4));
            setD(r);
            return true;
        }
        if (prefix == 0xF2 && op == 0x12) {  // movddup
            Vec256 b = rm.is_reg ? B() : B(8), r;
            for (int i = 0; i < width / 8; ++i)
                set_lane(r, i, 8, lane(b, rm.is_reg ? i & ~1 : 0, 8));
            setD(r);
            return true;
        }
        if (prefix == 0x66 && op == 0x12 && rm.is_reg) return false;
        bool load = op == 0x12 || op == 0x16;
        bool high = op == 0x16 || op == 0x17;
        if (load) {
            if (rm.is_reg) {  // movhlps (12) / movlhps handled as 16 reg? Python: 16 reg = movlhps
                Vec256 r = A();
                if (op == 0x12) { r.w[0] = ymm[rm.where].w[1]; }
                else { r.w[1] = ymm[rm.where].w[0]; }
                vec_set_dest(dst, r, vex, false);
            } else {
                Vec256 r = ymm[dst];
                if (vex) r = A();
                uint64_t v = read_int(rm.where, 8);
                if (high) r.w[1] = v; else r.w[0] = v;
                vec_set_dest(dst, r, vex, false);
            }
        } else {
            uint64_t v = high ? ymm[dst].w[1] : ymm[dst].w[0];
            if (rm.is_reg) return false;
            write_int(rm.where, v, 8);
        }
        return true;
    }
    if (op == 0x14 || op == 0x15) {  // unpckl/h ps/pd
        Vec256 a = A(), b = B(), r;
        int lb = pd ? 8 : 4, n = width / lb;
        for (int half = 0; half < width / 16; ++half) {
            int base = half * (16 / lb), hn = 16 / lb / 2;
            for (int i = 0; i < hn; ++i) {
                int src = base + (op == 0x15 ? hn + i : i);
                set_lane(r, base + 2 * i, lb, lane(a, src, lb));
                set_lane(r, base + 2 * i + 1, lb, lane(b, src, lb));
            }
        }
        (void)n;
        setD(r);
        return true;
    }
    if (op == 0x2A) {  // cvtsi2ss/sd
        int size = (c.rex & 8) ? 8 : 4;
        int64_t v = sext(rm_get(rm, size, c.rex_present), size * 8);
        Vec256 r = A();
        if (prefix == 0xF2) set_lane(r, 0, 8, bits_of((double)v));
        else if (prefix == 0xF3) set_lane(r, 0, 4, bits_of((float)v));
        else return false;
        vec_set_dest(dst, r, vex, false);
        return true;
    }
    if (op == 0x2C || op == 0x2D) {  // cvtt/cvt ss/sd to si
        bool ispd = prefix == 0xF2;
        if (prefix != 0xF2 && prefix != 0xF3) return false;
        double v = rm.is_reg ? (ispd ? ld(ymm[rm.where], 0) : lf(ymm[rm.where], 0))
                             : (ispd ? f64_of(read_int(rm.where, 8))
                                     : f32_of((uint32_t)read_int(rm.where, 4)));
        int64_t r;
        if (std::isnan(v)) r = (c.rex & 8) ? INT64_MIN : INT32_MIN;
        else {
            double t = op == 0x2C ? std::trunc(v) : std::nearbyint(v);
            r = (int64_t)t;
        }
        set_reg(dst, (uint64_t)r, (c.rex & 8) ? 8 : 4, c.rex_present);
        return true;
    }
    if (op == 0x2E || op == 0x2F) {  // ucomiss/comiss (+pd forms)
        bool ispd = prefix == 0x66;
        double a = ispd ? ld(ymm[dst], 0) : lf(ymm[dst], 0);
        double b = rm.is_reg ? (ispd ? ld(ymm[rm.where], 0) : lf(ymm[rm.where], 0))
                             : (ispd ? f64_of(read_int(rm.where, 8))
                                     : f32_of((uint32_t)read_int(rm.where, 4)));
        if (std::isnan(a) || std::isnan(b)) { zf = pf = cf = true; }
        else if (a > b) { zf = pf = cf = false; }
        else if (a < b) { zf = pf = false; cf = true; }
        else { zf = true; pf = cf = false; }
        sf = of = af = false;
        return true;
    }
    if (op == 0x50) {  // movmskps/pd
        if (rm.is_reg == false) return false;
        Vec256 b = ymm[rm.where];
        uint64_t r = 0;
        if (pd) { for (int i = 0; i < width / 8; ++i) if (lane(b, i, 8) >> 63) r |= 1ull << i; }
        else { for (int i = 0; i < width / 4; ++i) if (lane(b, i, 4) >> 31) r |= 1ull << i; }
        set_reg(dst, r, 4, c.rex_present);
        return true;
    }
    if (op >= 0x51 && op <= 0x5F) {  // FP arithmetic family
        bool scalar = prefix == 0xF2 || prefix == 0xF3;
        bool ispd = prefix == 0x66 || prefix == 0xF2;
        if (op == 0x54 || op == 0x55 || op == 0x56 || op == 0x57) {  // and/andn/or/xor
            if (scalar) return false;
            Vec256 a = A(), b = B(), r;
            for (int i = 0; i < 4; ++i)
                r.w[i] = op == 0x54 ? a.w[i] & b.w[i]
                         : op == 0x55 ? ~a.w[i] & b.w[i]
                         : op == 0x56 ? a.w[i] | b.w[i] : a.w[i] ^ b.w[i];
            setD(r);
            return true;
        }
        Vec256 a = A(), b = scalar ? B(ispd ? 8 : 4) : B();
        Vec256 r = scalar ? a : Vec256{};
        int lanes = scalar ? 1 : (ispd ? width / 8 : width / 4);
        for (int i = 0; i < lanes; ++i) {
            if (ispd) {
                double x = ld(a, i), y = ld(b, i), z = 0;
                switch (op) {
                    case 0x51: z = std::sqrt(y); break;
                    case 0x58: z = x + y; break;
                    case 0x59: z = x * y; break;
                    case 0x5A: z = (float)y; break;  // cvtpd2ps handled below
                    case 0x5B: z = y; break;
                    case 0x5C: z = x - y; break;
                    case 0x5D: z = std::fmin(x, y); break;
                    case 0x5E: z = x / y; break;
                    case 0x5F: z = std::fmax(x, y); break;
                    default: return false;
                }
                if (op == 0x5A && !scalar) { /* cvtpd2ps */ }
                else set_lane(r, i, 8, bits_of(z));
            } else {
                float x = lf(a, i), y = lf(b, i), z = 0;
                switch (op) {
                    case 0x51: z = std::sqrt(y); break;
                    case 0x52: z = 1.0f / std::sqrt(y); break;
                    case 0x53: z = 1.0f / y; break;
                    case 0x58: z = x + y; break;
                    case 0x59: z = x * y; break;
                    case 0x5A: z = y; break;  // cvtss2sd below
                    case 0x5B: z = y; break;
                    case 0x5C: z = x - y; break;
                    case 0x5D: z = std::fmin(x, y); break;
                    case 0x5E: z = x / y; break;
                    case 0x5F: z = std::fmax(x, y); break;
                    default: return false;
                }
                set_lane(r, i, 4, bits_of(z));
            }
        }
        // conversions / special forms
        if (op == 0x5A) {  // cvtps2pd(0)/cvtpd2ps(66)/cvtss2sd(F3)/cvtsd2ss(F2)
            Vec256 src = B();
            Vec256 out = scalar ? A() : Vec256{};
            if (prefix == 0) {
                int n = L ? 4 : 2;
                Vec256 s = rm.is_reg ? src : B(8);
                for (int i = 0; i < n; ++i) set_lane(out, i, 8, bits_of((double)lf(s, i)));
            } else if (prefix == 0x66) {
                int n = width / 8;
                for (int i = 0; i < n; ++i) set_lane(out, i, 4, bits_of((float)ld(src, i)));
            } else if (prefix == 0xF3) {
                double v = rm.is_reg ? lf(ymm[rm.where], 0)
                                     : f32_of((uint32_t)read_int(rm.where, 4));
                set_lane(out, 0, 8, bits_of(v));
            } else {
                double v = rm.is_reg ? ld(ymm[rm.where], 0)
                                     : f64_of(read_int(rm.where, 8));
                set_lane(out, 0, 4, bits_of((float)v));
            }
            if (scalar) vec_set_dest(dst, out, vex, false);
            else setD(out);
            return true;
        }
        if (op == 0x5B) {  // cvtdq2ps(0)/cvtps2dq(66)/cvttps2dq(F3)
            Vec256 src = B(), out;
            for (int i = 0; i < width / 4; ++i) {
                if (prefix == 0) set_lane(out, i, 4, bits_of((float)(int32_t)lane(src, i, 4)));
                else {
                    float y = lf(src, i);
                    int32_t v = std::isnan(y) ? INT32_MIN
                        : (int32_t)(prefix == 0xF3 ? std::trunc(y) : std::nearbyint(y));
                    set_lane(out, i, 4, (uint32_t)v);
                }
            }
            setD(out);
            return true;
        }
        if (scalar) vec_set_dest(dst, r, vex, false);
        else setD(r);
        return true;
    }
    if (op == 0xC2) {  // cmpps/pd/ss/sd imm8
        int imm = fetch1() & 7;
        bool scalar = prefix == 0xF2 || prefix == 0xF3;
        bool ispd = prefix == 0x66 || prefix == 0xF2;
        Vec256 a = A(), b = B(), r = scalar ? a : Vec256{};
        auto cmp = [&](double x, double y) {
            switch (imm) {
                case 0: return x == y; case 1: return x < y;
                case 2: return x <= y; case 3: return std::isnan(x) || std::isnan(y);
                case 4: return x != y; case 5: return !(x < y);
                case 6: return !(x <= y); default: return !(std::isnan(x) || std::isnan(y));
            }
        };
        int lanes = scalar ? 1 : (ispd ? width / 8 : width / 4);
        for (int i = 0; i < lanes; ++i) {
            if (ispd) set_lane(r, i, 8, cmp(ld(a, i), ld(b, i)) ? ~0ull : 0);
            else set_lane(r, i, 4, cmp(lf(a, i), lf(b, i)) ? 0xFFFFFFFFu : 0);
        }
        if (scalar) vec_set_dest(dst, r, vex, false); else setD(r);
        return true;
    }
    if (op == 0xC6) {  // shufps/pd imm8
        int imm = fetch1();
        Vec256 a = A(), b = B(), r;
        if (pd) {
            for (int half = 0; half < width / 16; ++half) {
                set_lane(r, half * 2, 8, lane(a, half * 2 + (imm & 1), 8));
                set_lane(r, half * 2 + 1, 8, lane(b, half * 2 + ((imm >> 1) & 1), 8));
            }
        } else {
            for (int half = 0; half < width / 16; ++half) {
                int base = half * 4;
                set_lane(r, base, 4, lane(a, base + (imm & 3), 4));
                set_lane(r, base + 1, 4, lane(a, base + ((imm >> 2) & 3), 4));
                set_lane(r, base + 2, 4, lane(b, base + ((imm >> 4) & 3), 4));
                set_lane(r, base + 3, 4, lane(b, base + ((imm >> 6) & 3), 4));
            }
        }
        setD(r);
        return true;
    }
    if (op == 0xD6) {  // movq r/m64, xmm (Python semantics)
        if (rm.is_reg) {
            ymm[rm.where].w[0] = ymm[dst].w[0];
            if (!vex) ymm[rm.where].w[1] = ymm[dst].w[1];
            else ymm[rm.where].w[1] = 0;
        } else write_int(rm.where, ymm[dst].w[0], 8);
        return true;
    }
    if (op == 0x6E || op == 0x7E) {  // movd/movq GPR<->xmm
        int size = (c.rex & 8) ? 8 : 4;
        if (op == 0x6E) {
            Vec256 r;
            r.w[0] = rm_get(rm, size, c.rex_present);
            vec_set_dest(dst, r, vex, false);
        } else if (prefix == 0xF3) {  // movq xmm, r/m64
            Vec256 r;
            r.w[0] = rm.is_reg ? ymm[rm.where].w[0] : read_int(rm.where, 8);
            vec_set_dest(dst, r, vex, false);
        } else {  // movd/movq r/m, xmm (66 0F 7E store; REX.W 64-bit)
            // Previously decoded as a load into xmm, zeroing the
            // source and leaving the destination untouched
            // (MSX1PaletteQuantizer extent_hint rect misread).
            uint64_t mask = size == 8 ? ~0ull : 0xFFFFFFFFull;
            rm_set(rm, ymm[dst].w[0] & mask, size, c.rex_present);
        }
        return true;
    }
    if (op == 0xE6) {  // cvtdq2pd(F3)/cvttpd2dq(66)/cvtpd2dq(F2)
        Vec256 src = B(), out;
        if (prefix == 0xF3) {
            int n = width / 8;
            for (int i = 0; i < n; ++i) {
                int32_t v = (int32_t)lane(src, i, 4);
                double y = (double)v;
                uint64_t bits;
                std::memcpy(&bits, &y, 8);
                set_lane(out, i, 8, bits);
            }
            setD(out);
            return true;
        }
        if (prefix == 0x66 || prefix == 0xF2) {
            int n = width / 8;
            for (int i = 0; i < n; ++i) {
                double y = ld(src, i);
                int32_t v = std::isnan(y) ? INT32_MIN
                    : (int32_t)(prefix == 0x66 ? std::trunc(y) : std::nearbyint(y));
                set_lane(out, i, 4, (uint32_t)v);
            }
            setD(out);
            return true;
        }
        return false;
    }
    if (op == 0xF0 && prefix == 0xF2) {  // lddqu
        setD(B());
        return true;
    }
    // ---- packed integer ----
    auto packed = [&](auto fn, int lb) {
        Vec256 a = A(), b = B(), r;
        for (int i = 0; i < width / lb; ++i)
            set_lane(r, i, lb, fn(lane(a, i, lb), lane(b, i, lb)));
        setD(r);
        return true;
    };
    auto sat = [](int64_t v, int lb, bool sign) -> uint64_t {
        if (sign) {
            int64_t lo = -(1ll << (lb * 8 - 1)), hi = (1ll << (lb * 8 - 1)) - 1;
            return (uint64_t)clampi(v, lo, hi) & mask_bits(lb * 8);
        }
        return (uint64_t)clampi(v, 0, (1ll << (lb * 8)) - 1);
    };
    switch (op) {
        case 0xDB: return packed([](uint64_t a, uint64_t b) { return a & b; }, 8);
        case 0xDF: return packed([](uint64_t a, uint64_t b) { return ~a & b; }, 8);
        case 0xEB: return packed([](uint64_t a, uint64_t b) { return a | b; }, 8);
        case 0xEF: return packed([](uint64_t a, uint64_t b) { return a ^ b; }, 8);
        case 0xFC: return packed([](uint64_t a, uint64_t b) { return (a & 0xFF) + (b & 0xFF); }, 1);
        case 0xFD: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFF) + (b & 0xFFFF); }, 2);
        case 0xFE: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFFFFFFull) + (b & 0xFFFFFFFFull); }, 4);
        case 0xD4: return packed([](uint64_t a, uint64_t b) { return a + b; }, 8);
        case 0xF8: return packed([](uint64_t a, uint64_t b) { return (a & 0xFF) - (b & 0xFF); }, 1);
        case 0xF9: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFF) - (b & 0xFFFF); }, 2);
        case 0xFA: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFFFFFFull) - (b & 0xFFFFFFFFull); }, 4);
        case 0xFB: return packed([](uint64_t a, uint64_t b) { return a - b; }, 8);
        case 0xEC: return packed([&](uint64_t a, uint64_t b) {
            return sat(sext(a, 8) + sext(b, 8), 1, true); }, 1);
        case 0xED: return packed([&](uint64_t a, uint64_t b) {
            return sat(sext(a, 16) + sext(b, 16), 2, true); }, 2);
        case 0xDC: return packed([&](uint64_t a, uint64_t b) {
            return sat((int64_t)(a & 0xFF) + (b & 0xFF), 1, false); }, 1);
        case 0xDD: return packed([&](uint64_t a, uint64_t b) {
            return sat((int64_t)(a & 0xFFFF) + (b & 0xFFFF), 2, false); }, 2);
        case 0xE8: return packed([&](uint64_t a, uint64_t b) {
            return sat(sext(a, 8) - sext(b, 8), 1, true); }, 1);
        case 0xE9: return packed([&](uint64_t a, uint64_t b) {
            return sat(sext(a, 16) - sext(b, 16), 2, true); }, 2);
        case 0xD8: return packed([&](uint64_t a, uint64_t b) {
            return sat((int64_t)(a & 0xFF) - (b & 0xFF), 1, false); }, 1);
        case 0xD9: return packed([&](uint64_t a, uint64_t b) {
            return sat((int64_t)(a & 0xFFFF) - (b & 0xFFFF), 2, false); }, 2);
        case 0x74: return packed([](uint64_t a, uint64_t b) { return (a & 0xFF) == (b & 0xFF) ? 0xFFull : 0; }, 1);
        case 0x75: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFF) == (b & 0xFFFF) ? 0xFFFFull : 0; }, 2);
        case 0x76: return packed([](uint64_t a, uint64_t b) { return (a & 0xFFFFFFFFull) == (b & 0xFFFFFFFFull) ? 0xFFFFFFFFull : 0; }, 4);
        case 0x64: return packed([](uint64_t a, uint64_t b) { return sext(a, 8) > sext(b, 8) ? 0xFFull : 0; }, 1);
        case 0x65: return packed([](uint64_t a, uint64_t b) { return sext(a, 16) > sext(b, 16) ? 0xFFFFull : 0; }, 2);
        case 0x66: return packed([](uint64_t a, uint64_t b) { return sext(a, 32) > sext(b, 32) ? 0xFFFFFFFFull : 0; }, 4);
        case 0xD5: return packed([](uint64_t a, uint64_t b) {
            return (uint64_t)(sext(a, 16) * sext(b, 16)) & 0xFFFF; }, 2);
        case 0xE4: return packed([](uint64_t a, uint64_t b) {
            return (uint64_t)(sext(a, 16) * sext(b, 16)) >> 16 & 0xFFFF; }, 2);
        case 0xE5: return packed([](uint64_t a, uint64_t b) {
            return ((a & 0xFFFF) * (b & 0xFFFF)) >> 16 & 0xFFFF; }, 2);
        case 0xF4: return packed([](uint64_t a, uint64_t b) {
            return (a & 0xFFFFFFFFull) * (b & 0xFFFFFFFFull); }, 8);
        case 0xF5: {  // pmaddwd
            Vec256 a = A(), b = B(), r;
            for (int i = 0; i < width / 4; ++i) {
                int64_t v = sext(lane(a, 2 * i, 2), 16) * sext(lane(b, 2 * i, 2), 16) +
                            sext(lane(a, 2 * i + 1, 2), 16) * sext(lane(b, 2 * i + 1, 2), 16);
                set_lane(r, i, 4, (uint32_t)v);
            }
            setD(r); return true;
        }
        case 0xF6: {  // psadbw
            Vec256 a = A(), b = B(), r;
            for (int h = 0; h < width / 16; ++h) {
                for (int q = 0; q < 2; ++q) {
                    int sum = 0;
                    for (int i = 0; i < 8; ++i)
                        sum += std::abs((int)lane(a, h * 16 + q * 8 + i, 1) -
                                        (int)lane(b, h * 16 + q * 8 + i, 1));
                    set_lane(r, h * 8 + q * 4, 2, sum);
                }
            }
            setD(r); return true;
        }
        case 0xE0: return packed([](uint64_t a, uint64_t b) {
            return ((a & 0xFF) + (b & 0xFF) + 1) >> 1; }, 1);  // pavgb
        case 0xE3: return packed([](uint64_t a, uint64_t b) {
            return ((a & 0xFFFF) + (b & 0xFFFF) + 1) >> 1; }, 2);  // pavgw
        case 0xDA: return packed([](uint64_t a, uint64_t b) {
            return std::min(a & 0xFF, b & 0xFF); }, 1);  // pminub
        case 0xDE: return packed([](uint64_t a, uint64_t b) {
            return std::max(a & 0xFF, b & 0xFF); }, 1);  // pmaxub
        case 0xEA: return packed([](uint64_t a, uint64_t b) {
            return (uint64_t)std::min(sext(a, 16), sext(b, 16)) & 0xFFFF; }, 2);
        case 0xEE: return packed([](uint64_t a, uint64_t b) {
            return (uint64_t)std::max(sext(a, 16), sext(b, 16)) & 0xFFFF; }, 2);
        case 0xD7: {  // pmovmskb
            if (!rm.is_reg) return false;
            uint64_t r = 0;
            for (int i = 0; i < width; ++i)
                if (lane(ymm[rm.where], i, 1) & 0x80) r |= 1ull << i;
            set_reg(dst, r, 4, c.rex_present);
            return true;
        }
        case 0xF7: {  // maskmovdqu (66) / maskmovq
            if (rm.is_reg) return false;
            Vec256 a = ymm[dst], maskv = ymm[rm.where];
            for (int i = 0; i < 16; ++i)
                if (lane(maskv, i, 1) & 0x80)
                    write_int(reg[7] + i, lane(a, i, 1), 1);
            return true;
        }
        case 0x60: case 0x61: case 0x62: case 0x63:
        case 0x67: case 0x68: case 0x69: case 0x6A: case 0x6B: {
            // punpckl/h bw(60/68) wd(61/69) dq(62/6A) qdq(6C/6D below);
            // packsswb 63, packssdw 6B, packuswb 67
            Vec256 a = A(), b = B(), r;
            if (op == 0x63 || op == 0x6B || op == 0x67) {
                int lb = op == 0x6B ? 4 : 2, ob = lb / 2;
                for (int h = 0; h < width / 16; ++h) {
                    for (int i = 0; i < 16 / lb; ++i) {
                        int64_t va = sext(lane(a, h * (16 / lb) + i, lb), lb * 8);
                        int64_t vb = sext(lane(b, h * (16 / lb) + i, lb), lb * 8);
                        uint64_t pa = op == 0x67 ? sat(va, ob, false) : sat(va, ob, true);
                        uint64_t pb = op == 0x67 ? sat(vb, ob, false) : sat(vb, ob, true);
                        set_lane(r, h * (16 / ob) + i, ob, pa);
                        set_lane(r, h * (16 / ob) + 16 / lb + i, ob, pb);
                    }
                }
                setD(r); return true;
            }
            int lb = op == 0x60 || op == 0x68 ? 1 : op == 0x61 || op == 0x69 ? 2 : 4;
            bool high = op >= 0x68;
            for (int h = 0; h < width / 16; ++h) {
                int base = h * (16 / lb), hn = 16 / lb / 2;
                for (int i = 0; i < hn; ++i) {
                    int src = base + (high ? hn + i : i);
                    set_lane(r, base + 2 * i, lb, lane(a, src, lb));
                    set_lane(r, base + 2 * i + 1, lb, lane(b, src, lb));
                }
            }
            setD(r); return true;
        }
        case 0x6C: case 0x6D: {  // punpckl/hqdq
            Vec256 a = A(), b = B(), r;
            for (int h = 0; h < width / 16; ++h) {
                int i = op == 0x6D ? 1 : 0;
                r.w[h * 2] = a.w[h * 2 + i];
                r.w[h * 2 + 1] = b.w[h * 2 + i];
            }
            setD(r); return true;
        }
        case 0x70: {  // pshufd(66)/pshufhw(F3)/pshuflw(F2)/pshufw(0)
            int imm = fetch1();
            Vec256 b = B(), r;
            if (prefix == 0x66) {
                for (int h = 0; h < width / 16; ++h)
                    for (int i = 0; i < 4; ++i)
                        set_lane(r, h * 4 + i, 4, lane(b, h * 4 + ((imm >> (2 * i)) & 3), 4));
            } else if (prefix == 0xF3 || prefix == 0xF2) {
                for (int h = 0; h < width / 16; ++h) {
                    for (int i = 0; i < 8; ++i) {
                        int half = prefix == 0xF3 ? 4 : 0;
                        uint64_t v = (i >= half && i < half + 4)
                            ? lane(b, h * 8 + half + ((imm >> (2 * (i - half))) & 3), 2)
                            : lane(b, h * 8 + i, 2);
                        set_lane(r, h * 8 + i, 2, v);
                    }
                }
            } else {
                Vec256 s = rm.is_reg ? b : B(8);
                for (int i = 0; i < 4; ++i)
                    set_lane(r, i, 2, lane(s, (imm >> (2 * i)) & 3, 2));
                ymm[dst].w[0] = r.w[0];
                return true;
            }
            setD(r); return true;
        }
        case 0x71: case 0x72: case 0x73: {  // shift imm groups
            int digit = dst & 7;
            int imm = fetch1();
            Vec256 b = vex ? A() : B(), r;
            int lb = op == 0x71 ? 2 : op == 0x72 ? 4 : 8;
            if (op == 0x73 && (digit == 3 || digit == 7)) {  // psrldq/pslldq
                int bytes = imm;
                for (int h = 0; h < width / 16; ++h)
                    for (int i = 0; i < 16; ++i) {
                        int src = digit == 3 ? i + bytes : i - bytes;
                        set_lane(r, h * 16 + i, 1,
                                 src >= 0 && src < 16 ? lane(b, h * 16 + src, 1) : 0);
                    }
                // dest is rm register (digit form): write back to rm
                if (rm.is_reg) { if (L) ymm[rm.where] = r; else if (vex) { ymm[rm.where] = Vec256{}; ymm[rm.where].w[0] = r.w[0]; ymm[rm.where].w[1] = r.w[1]; } else { ymm[rm.where].w[0] = r.w[0]; ymm[rm.where].w[1] = r.w[1]; } }
                return true;
            }
            if (digit != 2 && digit != 4 && digit != 6) return false;
            for (int i = 0; i < width / lb; ++i) {
                uint64_t v = lane(b, i, lb), out;
                if (digit == 6) out = imm >= lb * 8 ? 0 : (v << imm);
                else if (digit == 2) out = imm >= lb * 8 ? 0 : (v >> imm);
                else out = imm >= lb * 8 ? (sext(v, lb * 8) < 0 ? mask_bits(lb * 8) : 0)
                                          : (uint64_t)(sext(v, lb * 8) >> imm);
                set_lane(r, i, lb, out & mask_bits(lb * 8));
            }
            if (rm.is_reg) { if (L) ymm[rm.where] = r; else if (vex) { ymm[rm.where] = Vec256{}; ymm[rm.where].w[0] = r.w[0]; ymm[rm.where].w[1] = r.w[1]; } else { ymm[rm.where].w[0] = r.w[0]; ymm[rm.where].w[1] = r.w[1]; } }
            return true;
        }
        case 0xD1: case 0xD2: case 0xD3: case 0xE1: case 0xE2:
        case 0xF1: case 0xF2: case 0xF3: {  // shift by xmm count
            int lb = (op == 0xD1 || op == 0xE1 || op == 0xF1) ? 2
                     : (op == 0xD2 || op == 0xE2 || op == 0xF2) ? 4 : 8;
            int kind = op >= 0xF1 ? 6 : op >= 0xE1 ? 4 : 2;  // psll/psra/psrl
            Vec256 a = A(), cnt = B(16), r;
            uint64_t n = cnt.w[0];
            for (int i = 0; i < width / lb; ++i) {
                uint64_t v = lane(a, i, lb), out;
                if (kind == 6) out = n >= (uint64_t)lb * 8 ? 0 : v << n;
                else if (kind == 2) out = n >= (uint64_t)lb * 8 ? 0 : v >> n;
                else out = n >= (uint64_t)lb * 8
                    ? (sext(v, lb * 8) < 0 ? mask_bits(lb * 8) : 0)
                    : (uint64_t)(sext(v, lb * 8) >> n);
                set_lane(r, i, lb, out & mask_bits(lb * 8));
            }
            setD(r); return true;
        }
        case 0xC4: {  // pinsrw
            int imm = fetch1();
            Vec256 r = A();
            set_lane(r, imm & 7, 2, rm_get(rm, 2, c.rex_present));
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0xC5: {  // pextrw
            int imm = fetch1();
            if (!rm.is_reg) return false;
            set_reg(dst, lane(ymm[rm.where], imm & 7, 2), 4, c.rex_present);
            return true;
        }
        case 0x7C: {  // haddps(66)/haddpd? F2=haddpd, 66? actually haddpd=66, haddps=F2
            Vec256 a = A(), b = B(), r;
            if (prefix == 0x66) {
                for (int h = 0; h < width / 16; ++h) {
                    set_lane(r, h * 2, 8, bits_of(ld(a, h * 2) + ld(a, h * 2 + 1)));
                    set_lane(r, h * 2 + 1, 8, bits_of(ld(b, h * 2) + ld(b, h * 2 + 1)));
                }
            } else if (prefix == 0xF2) {
                for (int h = 0; h < width / 16; ++h) {
                    set_lane(r, h * 4, 4, bits_of(lf(a, h * 4) + lf(a, h * 4 + 1)));
                    set_lane(r, h * 4 + 1, 4, bits_of(lf(a, h * 4 + 2) + lf(a, h * 4 + 3)));
                    set_lane(r, h * 4 + 2, 4, bits_of(lf(b, h * 4) + lf(b, h * 4 + 1)));
                    set_lane(r, h * 4 + 3, 4, bits_of(lf(b, h * 4 + 2) + lf(b, h * 4 + 3)));
                }
            } else return false;
            setD(r); return true;
        }
        case 0x7D: {  // hsubpd(66)/hsubps(F2)
            Vec256 a = A(), b = B(), r;
            if (prefix == 0x66) {
                for (int h = 0; h < width / 16; ++h) {
                    set_lane(r, h * 2, 8, bits_of(ld(a, h * 2) - ld(a, h * 2 + 1)));
                    set_lane(r, h * 2 + 1, 8, bits_of(ld(b, h * 2) - ld(b, h * 2 + 1)));
                }
            } else if (prefix == 0xF2) {
                for (int h = 0; h < width / 16; ++h) {
                    set_lane(r, h * 4, 4, bits_of(lf(a, h * 4) - lf(a, h * 4 + 1)));
                    set_lane(r, h * 4 + 1, 4, bits_of(lf(a, h * 4 + 2) - lf(a, h * 4 + 3)));
                    set_lane(r, h * 4 + 2, 4, bits_of(lf(b, h * 4) - lf(b, h * 4 + 1)));
                    set_lane(r, h * 4 + 3, 4, bits_of(lf(b, h * 4 + 2) - lf(b, h * 4 + 3)));
                }
            } else return false;
            setD(r); return true;
        }
        case 0xD0: {  // addsubpd(66)/addsubps(F2)
            Vec256 a = A(), b = B(), r;
            if (prefix == 0x66) {
                for (int i = 0; i < width / 8; ++i)
                    set_lane(r, i, 8, bits_of(i % 2 ? ld(a, i) + ld(b, i)
                                                     : ld(a, i) - ld(b, i)));
            } else if (prefix == 0xF2) {
                for (int i = 0; i < width / 4; ++i)
                    set_lane(r, i, 4, bits_of(i % 2 ? lf(a, i) + lf(b, i)
                                                     : lf(a, i) - lf(b, i)));
            } else return false;
            setD(r); return true;
        }
        default: return false;
    }
}
// ---- 0F38 / 0F3A (SSSE3/SSE4.1/AVX2 subset mirroring Python) ----
bool X86::exec_sse_0f38(int op, const VecCtx& c) {
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1, b_bit = c.rex & 1;
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32);
    int dst = rm.reg, src1 = vex ? c.vvvv : dst;
    auto A = [&]() { return vec_src(Rm{0, true, (uint64_t)src1}, width); };
    auto B = [&](int bytes = -1) { return vec_src(rm, bytes < 0 ? width : bytes); };
    auto setD = [&](const Vec256& v) { vec_set_dest(dst, v, vex, L); };
    if (bmi_0f38(op, c, rm)) return true;
    if (fma_aes_sha_0f38(op, c, rm)) return true;
    if (c.prefix != 0x66) return false;  // remaining 0F38 ops need 66
    Vec256 a = A(), b = B(), r;
    auto sat = [](int64_t v, int lb, bool sign) -> uint64_t {
        if (sign) return (uint64_t)clampi(v, -(1ll << (lb * 8 - 1)),
                                          (1ll << (lb * 8 - 1)) - 1) & mask_bits(lb * 8);
        return (uint64_t)clampi(v, 0, (1ll << (lb * 8)) - 1);
    };
    switch (op) {
        case 0x00:  // pshufb
            for (int h = 0; h < width / 16; ++h)
                for (int i = 0; i < 16; ++i) {
                    uint64_t idx = lane(b, h * 16 + i, 1);
                    set_lane(r, h * 16 + i, 1,
                             idx & 0x80 ? 0 : lane(a, h * 16 + (idx & 15), 1));
                }
            break;
        case 0x01: case 0x02: case 0x03:  // phaddw/d, phaddsw
        case 0x05: case 0x06: case 0x07: {  // phsubw/d, phsubsw
            int lb = (op == 0x02 || op == 0x06) ? 4 : 2;
            bool sub = op >= 0x05, satur = op == 0x03 || op == 0x07;
            for (int h = 0; h < width / 16; ++h) {
                int base = h * (16 / lb), hn = 16 / lb / 2;
                for (int i = 0; i < hn; ++i) {
                    int64_t va = sext(lane(a, base + 2 * i, lb), lb * 8);
                    int64_t va2 = sext(lane(a, base + 2 * i + 1, lb), lb * 8);
                    int64_t vb = sext(lane(b, base + 2 * i, lb), lb * 8);
                    int64_t vb2 = sext(lane(b, base + 2 * i + 1, lb), lb * 8);
                    int64_t ra = sub ? va - va2 : va + va2;
                    int64_t rb = sub ? vb - vb2 : vb + vb2;
                    set_lane(r, base + i, lb, satur ? sat(ra, lb, true)
                                                    : (uint64_t)ra & mask_bits(lb * 8));
                    set_lane(r, base + hn + i, lb, satur ? sat(rb, lb, true)
                                                         : (uint64_t)rb & mask_bits(lb * 8));
                }
            }
            break;
        }
        case 0x04:  // pmaddubsw
            for (int i = 0; i < width / 2; ++i) {
                int64_t v = (int64_t)(lane(a, 2 * i, 1) & 0xFF) * sext(lane(b, 2 * i, 1), 8) +
                            (int64_t)(lane(a, 2 * i + 1, 1) & 0xFF) * sext(lane(b, 2 * i + 1, 1), 8);
                set_lane(r, i, 2, sat(v, 2, true));
            }
            break;
        case 0x08: case 0x09: case 0x0A: {  // psignb/w/d
            int lb = op == 0x08 ? 1 : op == 0x09 ? 2 : 4;
            for (int i = 0; i < width / lb; ++i) {
                int64_t s = sext(lane(b, i, lb), lb * 8);
                int64_t v = sext(lane(a, i, lb), lb * 8);
                set_lane(r, i, lb, (uint64_t)(s > 0 ? v : s < 0 ? -v : 0) & mask_bits(lb * 8));
            }
            break;
        }
        case 0x0B:  // pmulhrsw
            for (int i = 0; i < width / 2; ++i) {
                int64_t v = sext(lane(a, i, 2), 16) * sext(lane(b, i, 2), 16);
                set_lane(r, i, 2, (uint64_t)((v + (1 << 14)) >> 15) & 0xFFFF);
            }
            break;
        case 0x0C: case 0x0D: case 0x0E: case 0x0F:  // per-mem? blendv forms below
            return false;
        case 0x13:  // vcvtph2ps (F3? pp=0) -- not in Python subset
            return false;
        case 0x10: case 0x14: case 0x15: {
            // pblendvb/blendvps/blendvpd: implicit mask in xmm0
            // (measured: real Flinch all-operators path executes
            // 66 0F38 10; Python x86_min handles all three).
            Vec256 maskv = ymm[0];
            if (op == 0x10) {
                for (int i = 0; i < width; ++i)
                    set_lane(r, i, 1, lane(maskv, i, 1) & 0x80
                                          ? lane(b, i, 1) : lane(a, i, 1));
            } else if (op == 0x14) {
                for (int i = 0; i < width / 4; ++i)
                    set_lane(r, i, 4, lane(maskv, i, 4) & 0x80000000ull
                                          ? lane(b, i, 4) : lane(a, i, 4));
            } else {
                for (int i = 0; i < width / 8; ++i)
                    set_lane(r, i, 8, lane(maskv, i, 8) >> 63 ? lane(b, i, 8)
                                                               : lane(a, i, 8));
            }
            break;
        }
        case 0x17: {  // ptest
            bool z = true, cy = true;
            for (int i = 0; i < 4; ++i) {
                if (a.w[i] & b.w[i]) z = false;
                if (~a.w[i] & b.w[i]) cy = false;
            }
            zf = z; cf = cy; sf = of = af = pf = false;
            return true;
        }
        case 0x1C: case 0x1D: case 0x1E: {  // pabsb/w/d
            int lb = op == 0x1C ? 1 : op == 0x1D ? 2 : 4;
            for (int i = 0; i < width / lb; ++i) {
                int64_t v = sext(lane(b, i, lb), lb * 8);
                set_lane(r, i, lb, (uint64_t)(v < 0 ? -v : v) & mask_bits(lb * 8));
            }
            break;
        }
        case 0x20: case 0x21: case 0x22: case 0x23: case 0x24: case 0x25:
        case 0x30: case 0x31: case 0x32: case 0x33: case 0x34: case 0x35: {
            // pmovsx*/pmovzx*: bw20 wd21 dq22 bd23 bq24 wq25 (sx), +0x10 zx
            bool sign = op < 0x30;
            int kind = op & 0xF;
            // 20:bw 21:bd 22:bq 23:wd 24:wq 25:dq
            static const int kSb[6] = {1, 1, 1, 2, 2, 4};
            static const int kDb[6] = {2, 4, 8, 4, 8, 8};
            int sb = kSb[kind], db = kDb[kind];
            int n = 16 / db;
            Vec256 src = B(8);
            for (int i = 0; i < n; ++i) {
                uint64_t v = lane(src, i, sb);
                if (sign) v = (uint64_t)sext(v, sb * 8);
                set_lane(r, i, db, v & mask_bits(db * 8));
            }
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0x37:  // pcmpgtq
            for (int i = 0; i < width / 8; ++i)
                set_lane(r, i, 8, (int64_t)a.w[i] > (int64_t)b.w[i] ? ~0ull : 0);
            break;
        case 0x38: case 0x39: case 0x3A: case 0x3B:
        case 0x3C: case 0x3D: case 0x3E: case 0x3F: {
            // pminsb38 pminsd39 pminuw3A pminud3B pmaxsb3C pmaxsd3D pmaxuw3E pmaxud3F
            int lb = (op == 0x38 || op == 0x3C) ? 1
                     : (op == 0x3A || op == 0x3E) ? 2 : 4;
            bool sign = op == 0x38 || op == 0x39 || op == 0x3C || op == 0x3D;
            bool ismax = op >= 0x3C;
            for (int i = 0; i < width / lb; ++i) {
                uint64_t va = lane(a, i, lb), vb = lane(b, i, lb), out;
                if (sign) {
                    int64_t x = sext(va, lb * 8), y = sext(vb, lb * 8);
                    out = (uint64_t)(ismax ? std::max(x, y) : std::min(x, y));
                } else out = ismax ? std::max(va, vb) : std::min(va, vb);
                set_lane(r, i, lb, out & mask_bits(lb * 8));
            }
            break;
        }
        case 0x40:  // pmulld
            for (int i = 0; i < width / 4; ++i)
                set_lane(r, i, 4, (uint32_t)(sext(lane(a, i, 4), 32) *
                                             sext(lane(b, i, 4), 32)));
            break;
        case 0x41: {  // phminposuw
            int best_i = 0;
            uint64_t best = lane(b, 0, 2);
            for (int i = 1; i < 8; ++i)
                if (lane(b, i, 2) < best) { best = lane(b, i, 2); best_i = i; }
            set_lane(r, 0, 2, best);
            set_lane(r, 1, 2, best_i);
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0xDB: case 0xDC: case 0xDD: case 0xDE: case 0xDF:
            return false;  // AES-NI handled in fma_aes_sha_0f38 above
        case 0xCF:  // gf2p8mulb (66 0F38 CF; prefix gated above)
            gfni_exec_bytes(0, reinterpret_cast<const uint8_t*>(a.w),
                            reinterpret_cast<const uint8_t*>(b.w),
                            reinterpret_cast<uint8_t*>(r.w), width, 0);
            break;
        default: return false;
    }
    setD(r);
    return true;
}

bool X86::exec_sse_0f3a(int op, const VecCtx& c) {
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1, b_bit = c.rex & 1;
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32, 1);
    int dst = rm.reg, src1 = vex ? c.vvvv : dst;
    auto A = [&]() { return vec_src(Rm{0, true, (uint64_t)src1}, width); };
    auto B = [&](int bytes = -1) { return vec_src(rm, bytes < 0 ? width : bytes); };
    auto setD = [&](const Vec256& v) { vec_set_dest(dst, v, vex, L); };
    if (crypto_0f3a(op, c, rm)) return true;
    Vec256 a = A(), b = B(), r;
    auto round_mode = [](double v, int imm) {
        switch (imm & 3) {
            case 0: return std::nearbyint(v);
            case 1: return std::floor(v);
            case 2: return std::ceil(v);
            default: return std::trunc(v);
        }
    };
    switch (op) {
        case 0x08: case 0x09: {  // roundps/pd
            int imm = fetch1();
            if (op == 0x08) {
                for (int i = 0; i < width / 4; ++i)
                    set_lane(r, i, 4, bits_of((float)round_mode(lf(b, i), imm)));
            } else {
                for (int i = 0; i < width / 8; ++i)
                    set_lane(r, i, 8, bits_of(round_mode(ld(b, i), imm)));
            }
            break;
        }
        case 0x0A: case 0x0B: {  // roundss/sd
            int imm = fetch1();
            r = a;
            if (op == 0x0A) {
                float y = rm.is_reg ? lf(ymm[rm.where], 0)
                                    : f32_of((uint32_t)read_int(rm.where, 4));
                set_lane(r, 0, 4, bits_of((float)round_mode(y, imm)));
            } else {
                double y = rm.is_reg ? ld(ymm[rm.where], 0)
                                     : f64_of(read_int(rm.where, 8));
                set_lane(r, 0, 8, bits_of(round_mode(y, imm)));
            }
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0x0C: case 0x0D: {  // blendps/pd imm8
            int imm = fetch1();
            if (op == 0x0C) {
                for (int i = 0; i < width / 4; ++i)
                    set_lane(r, i, 4, (imm >> (i & 7)) & 1 ? lane(b, i, 4)
                                                            : lane(a, i, 4));
            } else {
                for (int i = 0; i < width / 8; ++i)
                    set_lane(r, i, 8, (imm >> (i & 3)) & 1 ? lane(b, i, 8)
                                                            : lane(a, i, 8));
            }
            break;
        }
        case 0x0E: {  // pblendw
            int imm = fetch1();
            for (int i = 0; i < width / 2; ++i)
                set_lane(r, i, 2, (imm >> (i & 7)) & 1 ? lane(b, i, 2)
                                                        : lane(a, i, 2));
            break;
        }
        case 0x0F: {  // palignr
            int imm = fetch1();
            for (int h = 0; h < width / 16; ++h)
                for (int i = 0; i < 16; ++i) {
                    int src = i + imm;
                    uint64_t v = src < 16 ? lane(b, h * 16 + src, 1)
                                 : src < 32 ? lane(a, h * 16 + src - 16, 1) : 0;
                    set_lane(r, h * 16 + i, 1, v);
                }
            break;
        }
        case 0x14: {  // pextrb
            int imm = fetch1();
            uint64_t v = lane(ymm[dst], imm & 15, 1);
            rm_set(rm, v, rm.is_reg ? 4 : 1, c.rex_present);
            return true;
        }
        case 0x15: {  // pextrw (3A form, store)
            int imm = fetch1();
            uint64_t v = lane(ymm[dst], imm & 7, 2);
            rm_set(rm, v, rm.is_reg ? 4 : 2, c.rex_present);
            return true;
        }
        case 0x16: {  // pextrd/q
            int imm = fetch1();
            if (c.rex & 8) rm_set(rm, ymm[dst].w[imm & 1], 8, c.rex_present);
            else rm_set(rm, lane(ymm[dst], imm & 3, 4), 4, c.rex_present);
            return true;
        }
        case 0x17: {  // extractps
            int imm = fetch1();
            rm_set(rm, lane(ymm[dst], imm & 3, 4), 4, c.rex_present);
            return true;
        }
        case 0x20: {  // pinsrb
            int imm = fetch1();
            r = a;
            set_lane(r, imm & 15, 1, rm_get(rm, rm.is_reg ? 4 : 1, c.rex_present));
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0x21: {  // insertps
            int imm = fetch1();
            r = a;
            uint64_t v = rm.is_reg ? lane(ymm[rm.where], (imm >> 6) & 3, 4)
                                   : read_int(rm.where, 4);
            set_lane(r, (imm >> 4) & 3, 4, v);
            for (int i = 0; i < 4; ++i)
                if ((imm >> i) & 1) set_lane(r, i, 4, 0);
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0x22: {  // pinsrd/q
            int imm = fetch1();
            r = a;
            if (c.rex & 8) set_lane(r, imm & 1, 8, rm_get(rm, 8, c.rex_present));
            else set_lane(r, imm & 3, 4, rm_get(rm, 4, c.rex_present));
            vec_set_dest(dst, r, vex, false);
            return true;
        }
        case 0x40: case 0x41: {  // dpps/dppd
            int imm = fetch1();
            if (op == 0x40) {
                for (int h = 0; h < width / 16; ++h) {
                    float sum = 0;
                    for (int i = 0; i < 4; ++i)
                        if ((imm >> (4 + i)) & 1)
                            sum += lf(a, h * 4 + i) * lf(b, h * 4 + i);
                    for (int i = 0; i < 4; ++i)
                        set_lane(r, h * 4 + i, 4,
                                 bits_of(((imm >> i) & 1) ? sum : 0.0f));
                }
            } else {
                for (int h = 0; h < width / 16; ++h) {
                    double sum = 0;
                    for (int i = 0; i < 2; ++i)
                        if ((imm >> (4 + i)) & 1)
                            sum += ld(a, h * 2 + i) * ld(b, h * 2 + i);
                    for (int i = 0; i < 2; ++i)
                        set_lane(r, h * 2 + i, 8,
                                 bits_of(((imm >> i) & 1) ? sum : 0.0));
                }
            }
            break;
        }
        case 0x42: {  // mpsadbw
            int imm = fetch1();
            for (int h = 0; h < width / 16; ++h) {
                for (int i = 0; i < 4; ++i) {
                    int sum = 0;
                    for (int j = 0; j < 4; ++j) {
                        int ai = (imm & 3) * 4 + j;
                        int bi = ((imm >> 2) & 1) * 4 + i + j;
                        sum += std::abs((int)lane(a, h * 16 + ai, 1) -
                                        (int)lane(b, h * 16 + bi, 1));
                    }
                    set_lane(r, h * 8 + i, 2, sum);
                }
            }
            break;
        }
        case 0x60: case 0x61: case 0x62: case 0x63: {
            // pcmpestri/m (60/61), pcmpistri/m (62/63): basic byte modes
            int imm = fetch1();
            bool explicit_len = op <= 0x61;
            int la = explicit_len ? (int)(reg[0] & 0xFFFFFFFFull) : 16;
            int lb = explicit_len ? (int)(reg[1] & 0xFFFFFFFFull) : 16;
            auto byte_at = [&](const Vec256& v, int i, int len) -> int {
                if (!explicit_len) {
                    // implicit: NUL terminates
                    for (int k = 0; k < i; ++k)
                        if (lane(v, k, 1) == 0) return -1;
                    int bv = (int)lane(v, i, 1);
                    return bv == 0 ? -1 : bv;
                }
                return i < std::abs(len) ? (int)lane(v, i, 1) : -1;
            };
            uint32_t mask = 0;
            int mode = (imm >> 2) & 3;
            for (int i = 0; i < 16; ++i) {
                int va = byte_at(a, i, la), vb = byte_at(b, i, lb);
                bool hit = false;
                if (va >= 0 && vb >= 0) {
                    if (mode == 0) {  // ranges: a pairs
                        hit = false;
                        for (int k = 0; k < 8; ++k) {
                            int lo = byte_at(a, 2 * k, la), hi = byte_at(a, 2 * k + 1, la);
                            if (lo >= 0 && hi >= 0 && vb >= lo && vb <= hi) hit = true;
                        }
                    } else if (mode == 1) {  // any in a
                        for (int k = 0; k < 16; ++k)
                            if (byte_at(a, k, la) == vb) hit = true;
                    } else if (mode == 2) hit = va == vb;
                    else hit = va == vb;  // ordered: simplified
                }
                if ((imm >> 4) & 1) hit = !hit && va >= 0 && vb >= 0;
                if (hit) mask |= 1u << i;
            }
            if (op & 1) {  // mask form -> xmm0
                Vec256 m;
                if ((imm >> 6) & 1) {
                    for (int i = 0; i < 16; ++i)
                        set_lane(m, i, 1, (mask >> i) & 1 ? 0xFF : 0);
                } else m.w[0] = mask;
                ymm[0].w[0] = m.w[0]; ymm[0].w[1] = m.w[1];
            } else {
                int idx = 16;
                for (int i = 0; i < 16; ++i)
                    if ((mask >> i) & 1) { idx = i; break; }
                reg[1] = idx;
            }
            zf = mask == 0;
            cf = mask != 0;
            sf = of = af = pf = false;
            return true;
        }
        case 0xCE: case 0xCF: {  // gf2p8affineqb / gf2p8affineinvqb
            if (c.prefix != 0x66) return false;
            int imm = fetch1();
            gfni_exec_bytes(op == 0xCE ? 1 : 2,
                            reinterpret_cast<const uint8_t*>(a.w),
                            reinterpret_cast<const uint8_t*>(b.w),
                            reinterpret_cast<uint8_t*>(r.w), width, imm);
            break;
        }
        default: return false;
    }
    setD(r);
    return true;
}

// ---- VEX decode ----
// VNNI/BF16 cores are defined with the EVEX section below.
enum VnniKind { VN_BUSD, VN_BSSD, VN_BSUD, VN_BUUD, VN_WSSD };
Vec512 vnni_dot(const Vec512& acc, const Vec512& src1, const Vec512& src2,
                int width, int kind, bool saturate);
Vec512 bf16_dot(const Vec512& acc, const Vec512& src1, const Vec512& src2,
                int width);
uint16_t f32_to_bf16(uint32_t bits);

void X86::exec_vex(int first, uint64_t start, uint64_t seg_base, bool addr32) {
    VecCtx c;
    c.vex = true; c.seg_base = seg_base; c.addr32 = addr32; c.start = start;
    int pp, w = 0;
    if (first == 0xC5) {
        int b1 = fetch1();
        c.rex = ((~b1 >> 7) & 1) << 2;  // R
        c.vvvv = (~b1 >> 3) & 0xF;
        c.L = (b1 >> 2) & 1;
        pp = b1 & 3;
        c.map = 1;
    } else {
        int b1 = fetch1(), b2 = fetch1();
        c.rex = (((~b1 >> 7) & 1) << 2) | (((~b1 >> 6) & 1) << 1) | ((~b1 >> 5) & 1);
        c.map = b1 & 0x1F;
        w = (b2 >> 7) & 1;
        c.vvvv = (~b2 >> 3) & 0xF;
        c.L = (b2 >> 2) & 1;
        pp = b2 & 3;
    }
    c.rex |= w << 3;
    c.rex_present = true;
    c.prefix = pp == 0 ? 0 : pp == 1 ? 0x66 : pp == 2 ? 0xF3 : 0xF2;
    int op = fetch1();
    if (c.map == 2 && (op == 0x49 || op == 0x4B || op == 0x5C ||
                       op == 0x5E)) {
        if (exec_amx(op, c)) return;
        throw UnsupportedOpcode(op, start, "VEX AMX-adjacent");
    }
    if (c.map == 2 && op >= 0x90 && op <= 0x93 && c.prefix == 0x66) {
        exec_gather_vex(op, c);  // AVX2 VSIB gather
        return;
    }
    {
        // exec_kop keys on map 1/3 (0F/0F3A); VecCtx.map is 1/2/3 here
        VecCtx kc = c;
        if (exec_kop(op, kc)) return;
    }
    if (c.map == 2 && !w && (op == 0x50 || op == 0x51 || op == 0x52 ||
                             op == 0x53 || op == 0x72)) {
        if (vex_vnni_bf16(op, c)) return;
    }
    bool ok = false;
    if (c.map == 1) ok = exec_sse(op, c);
    else if (c.map == 2) ok = vex_0f38(op, c);
    else if (c.map == 3) ok = vex_0f3a(op, c);
    if (!ok) throw UnsupportedOpcode(op, start, "VEX");
}
bool X86::vex_vnni_bf16(int op, const VecCtx& c) {
    // AVX-VNNI / AVX-VNNI-INT8 / AVX512-BF16 VEX forms (0F38 50-53
    // dot products, 72 bf16 converts).  False for prefix/op
    // combinations that are not these instructions (Python
    // _exec_vex_vnni_bf16).
    int width = c.L ? 256 : 128;
    int kind = -1;
    if (op == 0x50 || op == 0x51) {
        kind = c.prefix == 0x66 ? VN_BUSD
               : c.prefix == 0 ? VN_BUUD
               : c.prefix == 0xF3 ? VN_BSUD
               : c.prefix == 0xF2 ? VN_BSSD : -1;
        if (kind < 0) return false;
    } else if (op == 0x52 || op == 0x53) {
        if (c.prefix == 0x66) kind = VN_WSSD;
        else if (c.prefix == 0xF3 && op == 0x52) kind = -2;  // bf16
        else return false;
    } else if (c.prefix != 0xF3 && c.prefix != 0xF2) {
        return false;  // op 0x72 converts
    }
    Rm rm = decode_modrm((c.rex >> 2) & 1, (c.rex >> 1) & 1, c.rex & 1,
                         c.seg_base, c.addr32);
    Vec512 src1, src2, acc, r;
    std::memcpy(src1.w, ymm[c.vvvv].w, width / 8);
    std::memcpy(acc.w, ymm[rm.reg].w, width / 8);
    if (rm.is_reg)
        std::memcpy(src2.w, ymm[rm.where].w, width / 8);
    else
        read(rm.where, reinterpret_cast<uint8_t*>(src2.w), width / 8);
    auto lane32 = [](const Vec512& v, int i) {
        return (uint32_t)(v.w[i / 2] >> (32 * (i % 2)));
    };
    auto set16 = [](Vec512& v, int i, uint16_t x) {
        uint16_t* p = reinterpret_cast<uint16_t*>(v.w);
        p[i] = x;
    };
    if (op == 0x72 && c.prefix == 0xF3) {  // vcvtneps2bf16
        for (int i = 0; i < width / 32; ++i)
            set16(r, i, f32_to_bf16(lane32(src2, i)));
        ymm[rm.reg] = Vec256{};
        std::memcpy(ymm[rm.reg].w, r.w, width / 16);
        return true;
    }
    if (op == 0x72) {  // vcvtne2ps2bf16: src2 low, src1 high
        for (int i = 0; i < width / 32; ++i) {
            set16(r, i, f32_to_bf16(lane32(src2, i)));
            set16(r, width / 32 + i, f32_to_bf16(lane32(src1, i)));
        }
    } else if (kind == -2) {
        r = bf16_dot(acc, src1, src2, width);
    } else {
        r = vnni_dot(acc, src1, src2, width, kind,
                     op == 0x51 || op == 0x53);
    }
    ymm[rm.reg] = Vec256{};
    std::memcpy(ymm[rm.reg].w, r.w, width / 8);
    return true;
}

// ---- VEX-only ops (AVX/AVX2) not shared with legacy SSE table ----
bool X86::vex_0f38(int op, const VecCtx& c) {
    bool L = c.L;
    int width = L ? 32 : 16;
    auto decode = [&]() {
        return decode_modrm((c.rex >> 2) & 1, (c.rex >> 1) & 1, c.rex & 1,
                            c.seg_base, c.addr32);
    };
    switch (op) {
        case 0x18: case 0x19: case 0x1A: {  // vbroadcastss/sd/f128
            Rm rm = decode();
            Vec256 r;
            if (op == 0x18) {
                uint64_t v = rm.is_reg ? lane(ymm[rm.where], 0, 4)
                                       : read_int(rm.where, 4);
                for (int i = 0; i < width / 4; ++i) set_lane(r, i, 4, v);
            } else if (op == 0x19) {
                uint64_t v = rm.is_reg ? ymm[rm.where].w[0] : read_int(rm.where, 8);
                for (int i = 0; i < width / 8; ++i) set_lane(r, i, 8, v);
            } else {
                if (rm.is_reg) return false;
                Vec256 s = vec_src(rm, 16);
                r.w[0] = s.w[0]; r.w[1] = s.w[1]; r.w[2] = s.w[0]; r.w[3] = s.w[1];
            }
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x78: case 0x79: case 0x58: case 0x59: {  // vpbroadcastb/w/d/q
            Rm rm = decode();
            int lb = op == 0x78 ? 1 : op == 0x79 ? 2 : op == 0x58 ? 4 : 8;
            uint64_t v = rm.is_reg ? lane(ymm[rm.where], 0, lb)
                                   : read_int(rm.where, lb);
            Vec256 r;
            for (int i = 0; i < width / lb; ++i) set_lane(r, i, lb, v);
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x8C: case 0x8D: case 0x8E: case 0x8F:  // vpmaskmovd/q load/store
        case 0x2C: case 0x2D: case 0x2E: case 0x2F: {  // vmaskmovps/pd
            Rm rm = decode();
            bool store = (op & 1) != 0;
            bool ispd = (op == 0x2D || op == 0x2F || op == 0x8D || op == 0x8F);
            int lb = ispd ? 8 : 4;
            Vec256 maskv = ymm[c.vvvv];
            if (store) {
                if (rm.is_reg) return false;
                Vec256 src = ymm[rm.reg];
                for (int i = 0; i < width / lb; ++i)
                    if (lane(maskv, i, lb) >> (lb * 8 - 1))
                        write_int(rm.where + i * lb, lane(src, i, lb), lb);
            } else {
                Vec256 r;
                for (int i = 0; i < width / lb; ++i)
                    if (lane(maskv, i, lb) >> (lb * 8 - 1))
                        set_lane(r, i, lb, rm.is_reg ? lane(ymm[rm.where], i, lb)
                                                     : read_int(rm.where + i * lb, lb));
                vec_set_dest(rm.reg, r, true, L);
            }
            return true;
        }
        case 0x36: {  // vpermd / vpermps (66 = d, none = ps)
            Rm rm = decode();
            Vec256 idx = ymm[c.vvvv], src = vec_src(rm, 32), r;
            for (int i = 0; i < 8; ++i)
                set_lane(r, i, 4, lane(src, lane(idx, i, 4) & 7, 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x0C: {  // vpermilps reg form (0F38 0C)
            Rm rm = decode();
            Vec256 idx = ymm[c.vvvv], s = vec_src(rm, L ? 32 : 16), r;
            for (int i = 0; i < (L ? 8 : 4); ++i)
                set_lane(r, i, 4, lane(s, (i & ~3) + (lane(idx, i, 4) & 3), 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x16: {  // vpermps (0F38 16)
            Rm rm = decode();
            Vec256 idx = ymm[c.vvvv], src = vec_src(rm, 32), r;
            for (int i = 0; i < 8; ++i)
                set_lane(r, i, 4, lane(src, lane(idx, i, 4) & 7, 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x13: {  // vcvtph2ps
            Rm rm = decode();
            int n = L ? 8 : 4;
            Vec256 src = vec_src(rm, n * 2), r;
            for (int i = 0; i < n; ++i) {
                uint16_t h = (uint16_t)lane(src, i, 2);
                int sign = (h >> 15) & 1, exp = (h >> 10) & 31, frac = h & 1023;
                float v;
                if (exp == 0) v = std::ldexp((float)frac / 1024.0f, -14);
                else if (exp == 31) v = frac ? NAN : INFINITY;
                else v = std::ldexp(1.0f + (float)frac / 1024.0f, exp - 15);
                if (sign) v = -v;
                set_lane(r, i, 4, bits_of(v));
            }
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        default:
            return exec_sse_0f38(op, c);
    }
}
bool X86::vex_0f3a(int op, const VecCtx& c) {
    bool L = c.L;
    auto decode = [&]() {
        return decode_modrm((c.rex >> 2) & 1, (c.rex >> 1) & 1, c.rex & 1,
                            c.seg_base, c.addr32, 1);
    };
    switch (op) {
        case 0x18: {  // vinsertf128 / vinserti128
            Rm rm = decode();
            int imm = fetch1();
            Vec256 r = ymm[c.vvvv];
            Vec256 s = vec_src(rm, 16);
            if (imm & 1) { r.w[2] = s.w[0]; r.w[3] = s.w[1]; }
            else { r.w[0] = s.w[0]; r.w[1] = s.w[1]; }
            ymm[rm.reg] = r;
            return true;
        }
        case 0x19: {  // vextractf128 / vextracti128
            Rm rm = decode();
            int imm = fetch1();
            Vec256 s = ymm[rm.reg];
            uint64_t lo = imm & 1 ? s.w[2] : s.w[0];
            uint64_t hi = imm & 1 ? s.w[3] : s.w[1];
            if (rm.is_reg) {
                ymm[rm.where] = Vec256{};
                ymm[rm.where].w[0] = lo; ymm[rm.where].w[1] = hi;
            } else {
                write_int(rm.where, lo, 8);
                write_int(rm.where + 8, hi, 8);
            }
            return true;
        }
        case 0x06: {  // vperm2f128 / vperm2i128
            Rm rm = decode();
            int imm = fetch1();
            Vec256 a = ymm[c.vvvv], b = vec_src(rm, 32), r;
            auto pick = [&](int sel, uint64_t& lo, uint64_t& hi) {
                switch (sel & 3) {
                    case 0: lo = a.w[0]; hi = a.w[1]; break;
                    case 1: lo = a.w[2]; hi = a.w[3]; break;
                    case 2: lo = b.w[0]; hi = b.w[1]; break;
                    default: lo = b.w[2]; hi = b.w[3]; break;
                }
                if (sel & 8) lo = hi = 0;
            };
            pick(imm & 0xF, r.w[0], r.w[1]);
            pick((imm >> 4) & 0xF, r.w[2], r.w[3]);
            ymm[rm.reg] = r;
            return true;
        }
        case 0x00: {  // vpermilps imm / vpermq/vpermpd (66, W)
            Rm rm = decode();
            int imm = fetch1();
            Vec256 s = vec_src(rm, L ? 32 : 16), r;
            if (c.prefix == 0x66 && L) {  // vpermq/pd
                for (int i = 0; i < 4; ++i)
                    r.w[i] = s.w[(imm >> (2 * i)) & 3];
                ymm[rm.reg] = r;
            } else {
                for (int h = 0; h < (L ? 2 : 1); ++h)
                    for (int i = 0; i < 4; ++i)
                        set_lane(r, h * 4 + i, 4,
                                 lane(s, h * 4 + ((imm >> (2 * i)) & 3), 4));
                vec_set_dest(rm.reg, r, true, L);
            }
            return true;
        }
        case 0x04: {  // vpermilps imm8 (0F3A 04)
            Rm rm = decode();
            int imm = fetch1();
            Vec256 s = vec_src(rm, L ? 32 : 16), r;
            for (int h = 0; h < (L ? 2 : 1); ++h)
                for (int i = 0; i < 4; ++i)
                    set_lane(r, h * 4 + i, 4,
                             lane(s, h * 4 + ((imm >> (2 * i)) & 3), 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x02: {  // vpblendd
            Rm rm = decode();
            int imm = fetch1();
            Vec256 a = ymm[c.vvvv], b = vec_src(rm, L ? 32 : 16), r;
            for (int i = 0; i < (L ? 8 : 4); ++i)
                set_lane(r, i, 4, (imm >> i) & 1 ? lane(b, i, 4) : lane(a, i, 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x4A: {  // vblendvps (mask in imm8 reg field? actually is4)
            Rm rm = decode();
            int imm = fetch1();
            Vec256 maskv = ymm[(imm >> 4) & 0xF];
            Vec256 a = ymm[c.vvvv], b = vec_src(rm, L ? 32 : 16), r;
            for (int i = 0; i < (L ? 8 : 4); ++i)
                set_lane(r, i, 4, lane(maskv, i, 4) & 0x80000000ull
                                       ? lane(b, i, 4) : lane(a, i, 4));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x4B: {  // vblendvpd
            Rm rm = decode();
            int imm = fetch1();
            Vec256 maskv = ymm[(imm >> 4) & 0xF];
            Vec256 a = ymm[c.vvvv], b = vec_src(rm, L ? 32 : 16), r;
            for (int i = 0; i < (L ? 4 : 2); ++i)
                set_lane(r, i, 8, lane(maskv, i, 8) >> 63 ? lane(b, i, 8)
                                                           : lane(a, i, 8));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x4C: {  // vpblendvb
            Rm rm = decode();
            int imm = fetch1();
            Vec256 maskv = ymm[(imm >> 4) & 0xF];
            Vec256 a = ymm[c.vvvv], b = vec_src(rm, L ? 32 : 16), r;
            for (int i = 0; i < (L ? 32 : 16); ++i)
                set_lane(r, i, 1, lane(maskv, i, 1) & 0x80 ? lane(b, i, 1)
                                                            : lane(a, i, 1));
            vec_set_dest(rm.reg, r, true, L);
            return true;
        }
        case 0x1D: {  // vcvtps2ph
            Rm rm = decode();
            int imm = fetch1();
            (void)imm;
            Vec256 s = ymm[rm.reg];
            int n = L ? 8 : 4;
            Vec256 r;
            for (int i = 0; i < n; ++i) {
                float v = lf(s, i);
                uint32_t fb = bits_of(v);
                int sign = (fb >> 31) & 1;
                int exp = ((fb >> 23) & 0xFF) - 127 + 15;
                uint32_t frac = fb & 0x7FFFFF;
                uint16_t h;
                if (std::isnan(v)) h = 0x7E00;
                else if (exp >= 31) h = (uint16_t)((sign << 15) | 0x7C00);
                else if (exp <= 0) h = (uint16_t)(sign << 15);
                else h = (uint16_t)((sign << 15) | (exp << 10) | (frac >> 13));
                set_lane(r, i, 2, h);
            }
            if (rm.is_reg) {
                ymm[rm.where] = Vec256{};
                ymm[rm.where].w[0] = r.w[0];
                if (L) ymm[rm.where].w[1] = r.w[1];
            } else {
                write_int(rm.where, r.w[0], 8);
                if (L) write_int(rm.where + 8, r.w[1], 8);
            }
            return true;
        }
        default:
            return exec_sse_0f3a(op, c);
    }
}

// ---- BMI1/BMI2/ADX, FMA, AES-NI/VAES, SHA-NI, PCLMULQDQ, k-ops,
// AVX2 gather, EVEX/AVX-512 (port of the corresponding x86_min.py
// sections; semantics mirror the Python reference bit-for-bit,
// including its quirks, as verified by golden_test.py) ----
namespace {
// Vec512 lane access (lane_bits = 8/16/32/64).
uint64_t gl(const Vec512& v, int i, int lane_bits) {
    int bytes = lane_bits / 8;
    const uint8_t* p = reinterpret_cast<const uint8_t*>(v.w) + i * bytes;
    uint64_t r = 0;
    for (int j = bytes - 1; j >= 0; --j) r = (r << 8) | p[j];
    return r;
}
void sl(Vec512& v, int i, int lane_bits, uint64_t val) {
    int bytes = lane_bits / 8;
    uint8_t* p = reinterpret_cast<uint8_t*>(v.w) + i * bytes;
    for (int j = 0; j < bytes; ++j) p[j] = (val >> (8 * j)) & 0xFF;
}
int64_t gls(const Vec512& v, int i, int lane_bits) {
    return sext(gl(v, i, lane_bits), lane_bits);
}
Vec512 mask512(int width_bits) {
    Vec512 v;
    for (int i = 0; i < width_bits / 8; ++i)
        reinterpret_cast<uint8_t*>(v.w)[i] = 0xFF;
    return v;
}
Vec512 and512(const Vec512& a, const Vec512& b) {
    Vec512 r;
    for (int i = 0; i < 8; ++i) r.w[i] = a.w[i] & b.w[i];
    return r;
}
// FP lane unpack/pack at width_bits (128/256/512).  ps lanes are held
// as double (exact f32 values), mirroring Python's struct unpack.
std::vector<double> fp_unpack512(const Vec512& v, int width_bits, bool pd) {
    std::vector<double> out;
    if (pd) {
        for (int i = 0; i < width_bits / 64; ++i)
            out.push_back(f64_of(gl(v, i, 64)));
    } else {
        for (int i = 0; i < width_bits / 32; ++i)
            out.push_back((double)f32_of((uint32_t)gl(v, i, 32)));
    }
    return out;
}
Vec512 fp_pack512(const std::vector<double>& vals, int width_bits, bool pd) {
    Vec512 r;
    if (pd) {
        for (int i = 0; i < width_bits / 64 && i < (int)vals.size(); ++i)
            sl(r, i, 64, bits_of(vals[i]));
    } else {
        for (int i = 0; i < width_bits / 32 && i < (int)vals.size(); ++i)
            sl(r, i, 32, bits_of((float)vals[i]));
    }
    return r;
}
int64_t sat_lane(int64_t v, int lane_bits, bool sign) {
    if (sign)
        return clampi(v, -(1ll << (lane_bits - 1)),
                      (1ll << (lane_bits - 1)) - 1);
    return clampi(v, 0, (1ll << lane_bits) - 1);
}
// Python _cmp_pred (vcmpps/pd imm8 predicates 0-31).
bool cmp_pred(int imm, double x, double y) {
    bool unord = std::isnan(x) || std::isnan(y);
    if (imm >= 16) return cmp_pred(imm - 16, x, y);
    if (imm >= 8) {
        switch (imm) {
            case 8: return unord || x == y;
            case 9: return unord || !(x >= y);
            case 10: return unord || !(x > y);
            case 11: return false;
            case 12: return !unord && x != y;
            case 13: return !unord && x >= y;
            case 14: return !unord && x > y;
            default: return true;  // 15
        }
    }
    switch (imm & 7) {
        case 0: return !unord && x == y;
        case 1: return !unord && x < y;
        case 2: return !unord && x <= y;
        case 3: return unord;
        case 4: return unord || x != y;
        case 5: return unord || !(x < y);
        case 6: return unord || !(x <= y);
        default: return !unord;
    }
}
// Canonical NaNs matching Python float("nan") (positive) and Python
// arithmetic NaN on x86 (negative indefinite QNaN), so results do not
// depend on the host FPU's NaN sign/payload (ARM64 differs).
double nan_pos() { return f64_of(0x7FF8000000000000ull); }
double canon_arith_nan(double r) {
    return std::isnan(r) ? f64_of(0xFFF8000000000000ull) : r;
}
// Single-rounding FMA lane.  std::fma/fmaf compute the exact product
// plus addend and round once, which is what Python's Fraction path
// does; NaN/inf/exact-zero signs follow _fma_lane explicitly.
double fma_lane(double a, double b, double c, bool pd, bool negate_prod,
                bool subtract, int mode = 0) {
    if (std::isnan(a) || std::isnan(b) || std::isnan(c)) return nan_pos();
    if (std::isinf(a) || std::isinf(b)) {
        if (a == 0 || b == 0) return nan_pos();
        double prod = std::copysign(std::numeric_limits<double>::infinity(), a) *
                      std::copysign(1.0, b);
        if (negate_prod) prod = -prod;
        double add = subtract ? -c : c;
        if (std::isinf(add) && (add > 0) != (prod > 0)) return nan_pos();
        return prod;
    }
    if (std::isinf(c)) return subtract ? -c : c;
    bool prod_neg = (std::copysign(1.0, a) * std::copysign(1.0, b) < 0) !=
                    negate_prod;
    bool add_neg = (std::copysign(1.0, c) < 0) != subtract;
    if (mode != 0) {
        // exact product + addend, rounded once under mode
        FpParts pa = fp_parts(bits_of(a), true);
        FpParts pb = fp_parts(bits_of(b), true);
        FpParts pc = fp_parts(bits_of(c), true);
        if (!pd) {
            // operands are float32 values held in double; their
            // exact decomposition is the same either way
        }
        bool neg_zero = (prod_neg && add_neg) ||
                        (mode == 1 && prod_neg != add_neg);
        uint64_t bits = round_sum2_bits(
            prod_neg,
            big_u128((__uint128_t)pa.mant * pb.mant),
            pa.exp + pb.exp, add_neg, big_u128(pc.mant), pc.exp,
            pd ? 11 : 8, pd ? 52 : 23, mode, neg_zero);
        return pd ? f64_of(bits) : (double)f32_of((uint32_t)bits);
    }
    double x = negate_prod ? -a : a;
    double add = subtract ? -c : c;
    double r = pd ? std::fma(x, b, add)
                  : (double)std::fmaf((float)x, (float)b, (float)add);
    if (r == 0)
        return (prod_neg && add_neg) ? -0.0 : 0.0;
    return r;
}
// FMA family op 0x96-0xBF over lane lists; false = not an FMA kind.
bool fma_exec(int op, const std::vector<double>& dest,
              const std::vector<double>& s1, const std::vector<double>& s2,
              bool pd, std::vector<double>& out, int mode = 0) {
    int form = (op >> 4) & 3;  // 1=132, 2=213, 3=231
    int kind = op & 0x0F;
    out.clear();
    for (size_t i = 0; i < dest.size(); ++i) {
        double d = dest[i], v1 = s1[i], v2 = s2[i], x, y, c;
        if (form == 1) { x = d; y = v2; c = v1; }        // 132: d*s2+s1
        else if (form == 2) { x = v1; y = d; c = v2; }   // 213: s1*d+s2
        else { x = v1; y = v2; c = d; }                  // 231: s1*s2+d
        bool neg, sub;
        if (kind == 0x8 || kind == 0x9) { neg = sub = false; }
        else if (kind == 0xA || kind == 0xB) { neg = false; sub = true; }
        else if (kind == 0xC || kind == 0xD) { neg = true; sub = false; }
        else if (kind == 0xE || kind == 0xF) { neg = sub = true; }
        else if (kind == 0x6) { neg = false; sub = (i % 2 == 0); }
        else if (kind == 0x7) { neg = false; sub = (i % 2 == 1); }
        else return false;
        out.push_back(fma_lane(x, y, c, pd, neg, sub, mode));
    }
    return true;
}
// AES sbox generated from GF(2^8) inverse + affine map (as Python).
struct AesTables {
    uint8_t sbox[256], inv[256];
    AesTables() {
        for (int i = 0; i < 256; ++i) {
            int x = gf_inv(i), s = x;
            for (int rot = 1; rot <= 4; ++rot)
                s ^= ((x << rot) | (x >> (8 - rot))) & 0xFF;
            sbox[i] = (uint8_t)((s ^ 0x63) & 0xFF);
        }
        for (int i = 0; i < 256; ++i) inv[sbox[i]] = (uint8_t)i;
    }
    static int gf_mul(int a, int b) {
        int r = 0;
        while (b) {
            if (b & 1) r ^= a;
            a = ((a << 1) ^ (a & 0x80 ? 0x1B : 0)) & 0xFF;
            b >>= 1;
        }
        return r;
    }
    static int gf_inv(int a) {
        if (a == 0) return 0;
        int r = 1, base = a, e = 254;
        while (e) {
            if (e & 1) r = gf_mul(r, base);
            base = gf_mul(base, base);
            e >>= 1;
        }
        return r;
    }
};
const AesTables& aes_tables() {
    static const AesTables t;
    return t;
}
// One 128-bit AES round; state/key as 16 little-endian bytes.
// op: DB aesimc, DC aesenc, DD aesenclast, DE aesdec, DF aesdeclast.
void aes_round128(const uint8_t* state, const uint8_t* key, int op,
                  uint8_t* out) {
    const AesTables& t = aes_tables();
    uint8_t s[16];
    std::memcpy(s, state, 16);
    auto shift_rows = [&](bool inv) {
        uint8_t o[16];
        for (int r = 0; r < 4; ++r)
            for (int c = 0; c < 4; ++c) {
                int src_c = inv ? (c - r + 4) % 4 : (c + r) % 4;
                o[r + 4 * c] = s[r + 4 * src_c];
            }
        std::memcpy(s, o, 16);
    };
    auto mix_columns = [&](bool inv) {
        static const int kFwd[4] = {2, 3, 1, 1};
        static const int kInv[4] = {14, 11, 13, 9};
        const int* coef = inv ? kInv : kFwd;
        uint8_t o[16];
        for (int c = 0; c < 4; ++c)
            for (int r = 0; r < 4; ++r) {
                int v = 0;
                for (int i = 0; i < 4; ++i)
                    v ^= AesTables::gf_mul(coef[(i - r + 4) % 4],
                                           s[4 * c + i]);
                o[r + 4 * c] = (uint8_t)v;
            }
        std::memcpy(s, o, 16);
    };
    if (op == 0xDB) {  // aesimc (key ignored)
        mix_columns(true);
        std::memcpy(out, s, 16);
        return;
    }
    if (op == 0xDC || op == 0xDD) {
        shift_rows(false);
        for (auto& b : s) b = t.sbox[b];
        if (op == 0xDC) mix_columns(false);
    } else {
        shift_rows(true);
        for (auto& b : s) b = t.inv[b];
        if (op == 0xDE) mix_columns(true);
    }
    for (int i = 0; i < 16; ++i) out[i] = s[i] ^ key[i];
}
void clmul128(uint64_t a, uint64_t b, uint64_t& lo, uint64_t& hi) {
    lo = hi = 0;
    uint64_t xlo = a, xhi = 0;
    while (b) {
        if (b & 1) { lo ^= xlo; hi ^= xhi; }
        xhi = (xhi << 1) | (xlo >> 63);
        xlo <<= 1;
        b >>= 1;
    }
}
// IEEE half <-> float, round-to-nearest-even (Python struct '<e').
// Overflow saturates to inf here; Python struct.pack('<e') raises
// OverflowError instead (documented divergence, architectural value).
float f16_to_f32(uint16_t h) {
    int sign = (h >> 15) & 1, exp = (h >> 10) & 31, frac = h & 1023;
    float v;
    if (exp == 0) v = std::ldexp((float)frac / 1024.0f, -14);
    else if (exp == 31) v = frac ? NAN : INFINITY;
    else v = std::ldexp(1.0f + (float)frac / 1024.0f, exp - 15);
    return sign ? -v : v;
}
uint16_t f32_to_f16(float v) {
    uint32_t fb = bits_of(v);
    int sign = (fb >> 31) & 1;
    int exp = (int)((fb >> 23) & 0xFF) - 127;
    uint32_t frac = fb & 0x7FFFFF;
    if (std::isnan(v)) return (uint16_t)((sign << 15) | 0x7E00);
    if (exp >= 16) return (uint16_t)((sign << 15) | 0x7C00);  // inf/overflow
    if (exp < -25) return (uint16_t)(sign << 15);  // -25 may round up
    uint32_t m = frac | 0x800000;
    int shift;
    int hexp;
    if (exp >= -14) { hexp = exp + 15; shift = 13; }
    else { hexp = 0; shift = 13 + (-14 - exp); }
    uint32_t kept = m >> shift;
    uint32_t rem = m & ((1u << shift) - 1);
    uint32_t halfway = 1u << (shift - 1);
    if (rem > halfway || (rem == halfway && (kept & 1))) kept += 1;
    if (hexp == 0) {
        if (kept >= 0x400) return (uint16_t)((sign << 15) | 0x0400);
        return (uint16_t)((sign << 15) | kept);
    }
    if (kept >> 11) { kept >>= 1; hexp += 1; }
    if (hexp >= 31) return (uint16_t)((sign << 15) | 0x7C00);
    return (uint16_t)((sign << 15) | (hexp << 10) | (kept & 0x3FF));
}
// SM4 core (Python _sm4_exec): vsm4rnds4/vsm4key4 over
// independent 128-bit lanes in src1/src2 (width_bytes total,
// little-endian dwords, lowest first); four rounds per lane,
// produced words in production order.  Dest is not an input.
void sm4_exec(bool key_sched, const uint8_t* src1, const uint8_t* src2,
              uint8_t* out, int width_bytes) {
    static const uint8_t sbox[256] = {
        0xd6, 0x90, 0xe9, 0xfe, 0xcc, 0xe1, 0x3d, 0xb7,
        0x16, 0xb6, 0x14, 0xc2, 0x28, 0xfb, 0x2c, 0x05,
        0x2b, 0x67, 0x9a, 0x76, 0x2a, 0xbe, 0x04, 0xc3,
        0xaa, 0x44, 0x13, 0x26, 0x49, 0x86, 0x06, 0x99,
        0x9c, 0x42, 0x50, 0xf4, 0x91, 0xef, 0x98, 0x7a,
        0x33, 0x54, 0x0b, 0x43, 0xed, 0xcf, 0xac, 0x62,
        0xe4, 0xb3, 0x1c, 0xa9, 0xc9, 0x08, 0xe8, 0x95,
        0x80, 0xdf, 0x94, 0xfa, 0x75, 0x8f, 0x3f, 0xa6,
        0x47, 0x07, 0xa7, 0xfc, 0xf3, 0x73, 0x17, 0xba,
        0x83, 0x59, 0x3c, 0x19, 0xe6, 0x85, 0x4f, 0xa8,
        0x68, 0x6b, 0x81, 0xb2, 0x71, 0x64, 0xda, 0x8b,
        0xf8, 0xeb, 0x0f, 0x4b, 0x70, 0x56, 0x9d, 0x35,
        0x1e, 0x24, 0x0e, 0x5e, 0x63, 0x58, 0xd1, 0xa2,
        0x25, 0x22, 0x7c, 0x3b, 0x01, 0x21, 0x78, 0x87,
        0xd4, 0x00, 0x46, 0x57, 0x9f, 0xd3, 0x27, 0x52,
        0x4c, 0x36, 0x02, 0xe7, 0xa0, 0xc4, 0xc8, 0x9e,
        0xea, 0xbf, 0x8a, 0xd2, 0x40, 0xc7, 0x38, 0xb5,
        0xa3, 0xf7, 0xf2, 0xce, 0xf9, 0x61, 0x15, 0xa1,
        0xe0, 0xae, 0x5d, 0xa4, 0x9b, 0x34, 0x1a, 0x55,
        0xad, 0x93, 0x32, 0x30, 0xf5, 0x8c, 0xb1, 0xe3,
        0x1d, 0xf6, 0xe2, 0x2e, 0x82, 0x66, 0xca, 0x60,
        0xc0, 0x29, 0x23, 0xab, 0x0d, 0x53, 0x4e, 0x6f,
        0xd5, 0xdb, 0x37, 0x45, 0xde, 0xfd, 0x8e, 0x2f,
        0x03, 0xff, 0x6a, 0x72, 0x6d, 0x6c, 0x5b, 0x51,
        0x8d, 0x1b, 0xaf, 0x92, 0xbb, 0xdd, 0xbc, 0x7f,
        0x11, 0xd9, 0x5c, 0x41, 0x1f, 0x10, 0x5a, 0xd8,
        0x0a, 0xc1, 0x31, 0x88, 0xa5, 0xcd, 0x7b, 0xbd,
        0x2d, 0x74, 0xd0, 0x12, 0xb8, 0xe5, 0xb4, 0xb0,
        0x89, 0x69, 0x97, 0x4a, 0x0c, 0x96, 0x77, 0x7e,
        0x65, 0xb9, 0xf1, 0x09, 0xc5, 0x6e, 0xc6, 0x84,
        0x18, 0xf0, 0x7d, 0xec, 0x3a, 0xdc, 0x4d, 0x20,
        0x79, 0xee, 0x5f, 0x3e, 0xd7, 0xcb, 0x39, 0x48};
    auto rol = [](uint32_t x, int n) {
        return (x << n) | (x >> (32 - n));
    };
    auto get32 = [](const uint8_t* p, int i) {
        uint32_t v;
        std::memcpy(&v, p + 4 * i, 4);
        return v;
    };
    for (int base = 0; base < width_bytes / 4; base += 4) {
        uint32_t x0 = get32(src1, base), x1 = get32(src1, base + 1);
        uint32_t x2 = get32(src1, base + 2), x3 = get32(src1, base + 3);
        for (int j = 0; j < 4; ++j) {
            uint32_t word = x1 ^ x2 ^ x3 ^ get32(src2, base + j);
            uint32_t sub = 0;
            for (int i = 0; i < 4; ++i)
                sub |= (uint32_t)sbox[(word >> (8 * i)) & 0xFF]
                       << (8 * i);
            uint32_t t = key_sched
                ? sub ^ rol(sub, 13) ^ rol(sub, 23)
                : sub ^ rol(sub, 2) ^ rol(sub, 10) ^ rol(sub, 18)
                      ^ rol(sub, 24);
            uint32_t x4 = x0 ^ t;
            std::memcpy(out + 4 * (base + j), &x4, 4);
            x0 = x1; x1 = x2; x2 = x3; x3 = x4;
        }
    }
}
}  // namespace

void X86::sync_zmm_in() {
    for (int i = 0; i < 16; ++i) {
        zmm[i].w[0] = ymm[i].w[0]; zmm[i].w[1] = ymm[i].w[1];
        zmm[i].w[2] = ymm[i].w[2]; zmm[i].w[3] = ymm[i].w[3];
    }
}
void X86::sync_zmm_out() {
    for (int i = 0; i < 16; ++i) {
        ymm[i].w[0] = zmm[i].w[0]; ymm[i].w[1] = zmm[i].w[1];
        ymm[i].w[2] = zmm[i].w[2]; ymm[i].w[3] = zmm[i].w[3];
    }
}

// BMI1/BMI2/ADX in 0F38 space (Python _bmi_38).  rm already decoded.
bool X86::bmi_0f38(int op, const VecCtx& c, const Rm& rm) {
    int prefix = c.prefix;
    bool vex = c.vex;
    bool w = (c.rex >> 3) & 1;
    if (op == 0xF6 && !vex && (prefix == 0x66 || prefix == 0xF3)) {
        // adcx (66, CF) / adox (F3, OF)
        int size = w ? 8 : 4, bits = size * 8;
        uint64_t dst = get_reg(rm.reg, size, c.rex_present);
        uint64_t src = rm_get(rm, size, c.rex_present);
        bool carry = prefix == 0x66 ? cf : of;
        __uint128_t total = (__uint128_t)dst + src + (carry ? 1 : 0);
        if (prefix == 0x66) cf = (total >> bits) != 0;
        else of = (total >> bits) != 0;
        set_reg(rm.reg, (uint64_t)total, size, c.rex_present);
        return true;
    }
    if (!vex || (op != 0xF2 && op != 0xF3 && op != 0xF5 && op != 0xF6 &&
                 op != 0xF7))
        return false;
    int size = w ? 8 : 4, bits = size * 8;
    uint64_t mask = mask_bits(bits);
    int vvvv = c.vvvv;
    auto rm_val = [&]() { return rm_get(rm, size, c.rex_present); };
    auto set_sz = [&](uint64_t result) {
        zf = (result & mask) == 0;
        sf = (result >> (bits - 1)) & 1;
    };
    if (op == 0xF2 && prefix == 0) {  // andn
        uint64_t result = (~get_reg(vvvv, size, true) & mask) & rm_val();
        set_reg(rm.reg, result, size, c.rex_present);
        set_sz(result);
        cf = of = false;
        return true;
    }
    if (op == 0xF3 && prefix == 0) {  // blsi/blsmsk/blsr (dest=vvvv)
        int digit = rm.reg & 7;
        uint64_t src = rm_val(), result;
        if (digit == 3) { result = src & ((~src + 1) & mask); cf = src != 0; }
        else if (digit == 2) { result = (src ^ ((src - 1) & mask)) & mask; cf = src == 0; }
        else if (digit == 1) { result = src & ((src - 1) & mask); cf = src == 0; }
        else return false;
        set_reg(vvvv, result, size, true);
        set_sz(result);
        of = false;
        return true;
    }
    if (op == 0xF5 && prefix == 0) {  // bzhi
        uint64_t src = rm_val();
        uint64_t index = get_reg(vvvv, size, true) & 0xFF;
        uint64_t result = index >= (uint64_t)bits
                              ? src
                              : src & (index ? ((1ull << index) - 1) : 0);
        set_reg(rm.reg, result, size, c.rex_present);
        set_sz(result);
        cf = index >= (uint64_t)bits;
        of = false;
        return true;
    }
    if (op == 0xF5 && (prefix == 0xF2 || prefix == 0xF3)) {  // pdep/pext
        uint64_t src = get_reg(vvvv, size, true);
        uint64_t ctrl = rm_val(), result = 0;
        int bit = 0;
        for (int i = 0; i < bits; ++i) {
            if ((ctrl >> i) & 1) {
                if (prefix == 0xF2) {
                    if ((src >> bit) & 1) result |= 1ull << i;
                } else {
                    if ((src >> i) & 1) result |= 1ull << bit;
                }
                ++bit;
            }
        }
        set_reg(rm.reg, result, size, c.rex_present);
        return true;
    }
    if (op == 0xF6 && prefix == 0xF2) {  // mulx hi=reg, lo=vvvv, src=rdx
        uint64_t src = rm_val();
        __uint128_t prod = (__uint128_t)(reg[2] & mask) * src;
        set_reg(vvvv, (uint64_t)prod & mask, size, true);
        set_reg(rm.reg, (uint64_t)(prod >> bits) & mask, size,
                c.rex_present);
        return true;
    }
    if (op == 0xF7 && prefix == 0) {  // bextr
        uint64_t src = rm_val();
        uint64_t ctrl = get_reg(vvvv, size, true);
        uint64_t start = ctrl & 0xFF, length = (ctrl >> 8) & 0xFF;
        uint64_t result;
        if (start >= (uint64_t)bits) result = 0;
        else
            result = (src >> start) &
                     (length >= (uint64_t)bits
                          ? mask
                          : (length ? ((1ull << length) - 1) : 0));
        set_reg(rm.reg, result, size, c.rex_present);
        set_sz(result);
        cf = of = false;
        return true;
    }
    if (op == 0xF7 &&
        (prefix == 0x66 || prefix == 0xF2 || prefix == 0xF3)) {
        // shlx (66) / shrx (F2) / sarx (F3), count = vvvv
        uint64_t src = rm_val();
        uint64_t count = get_reg(vvvv, size, true) & (bits - 1);
        uint64_t result;
        if (prefix == 0x66) result = (src << count) & mask;
        else if (prefix == 0xF2) result = src >> count;
        else result = (uint64_t)(sext(src, bits) >> count) & mask;
        set_reg(rm.reg, result, size, c.rex_present);
        return true;
    }
    return false;
}

// FMA (VEX) + AES-NI/VAES + SHA-NI in 0F38 space (Python _sse_38 head).
bool X86::fma_aes_sha_0f38(int op, const VecCtx& c, const Rm& rm) {
    int prefix = c.prefix;
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;  // bytes
    bool w = (c.rex >> 3) & 1;
    int dst = rm.reg, src1 = vex ? c.vvvv : dst;
    if (vex && prefix == 0x66 && op >= 0x96 && op <= 0xBF &&
        (op & 0x0F) >= 0x6) {
        bool pd = w;
        bool scalar = (op & 0x0F) == 0x9 || (op & 0x0F) == 0xB ||
                      (op & 0x0F) == 0xD || (op & 0x0F) == 0xF;
        Vec512 dv, s1v, s2v;
        std::memcpy(dv.w, ymm[dst].w, width);
        std::memcpy(s1v.w, ymm[src1].w, width);
        Vec256 b = vec_src(rm, width);
        std::memcpy(s2v.w, b.w, width);
        std::vector<double> out;
        if (!fma_exec(op, fp_unpack512(dv, width * 8, pd),
                      fp_unpack512(s1v, width * 8, pd),
                      fp_unpack512(s2v, width * 8, pd), pd, out))
            return false;
        Vec512 r = fp_pack512(out, width * 8, pd);
        if (scalar) {
            // merge low lane into src1 low 128, VEX.128 dest write
            Vec256 merged = ymm[src1];
            if (pd) merged.w[0] = r.w[0];
            else set_lane(merged, 0, 4, (uint32_t)r.w[0]);
            vec_set_dest(dst, merged, true, false);
        } else {
            Vec256 rv;
            std::memcpy(rv.w, r.w, width);
            vec_set_dest(dst, rv, vex, L);
        }
        return true;
    }
    if (prefix == 0x66 && op >= 0xDB && op <= 0xDF) {  // AES-NI / VAES
        if (vex) {
            Vec256 a = ymm[src1], b = vec_src(rm, width), r;
            for (int base = 0; base < width; base += 16)
                aes_round128(reinterpret_cast<const uint8_t*>(a.w) + base,
                             reinterpret_cast<const uint8_t*>(b.w) + base, op,
                             reinterpret_cast<uint8_t*>(r.w) + base);
            vec_set_dest(dst, r, vex, L);
        } else {
            Vec256 b = vec_src(rm, 16), r;
            aes_round128(reinterpret_cast<const uint8_t*>(ymm[dst].w),
                         reinterpret_cast<const uint8_t*>(b.w), op,
                         reinterpret_cast<uint8_t*>(r.w));
            vec_set_dest(dst, r, false, false);  // legacy: upper preserved
        }
        return true;
    }
    if (prefix == 0 && !vex && op >= 0xC8 && op <= 0xCD) {  // SHA-NI
        uint32_t a[4], b[4], out[4];
        for (int i = 0; i < 4; ++i) {
            a[i] = (uint32_t)lane(ymm[dst], i, 4);
            b[i] = (uint32_t)lane(vec_src(rm, 16), i, 4);
        }
        auto rotr = [](uint32_t x, int n) {
            return (x >> n) | (x << (32 - n));
        };
        auto rotl = [](uint32_t x, int n) {
            return (x << n) | (x >> (32 - n));
        };
        if (op == 0xC8) {  // sha1nexte
            out[0] = b[0]; out[1] = b[1]; out[2] = b[2];
            out[3] = rotl(a[3], 30) + b[3];
        } else if (op == 0xC9) {  // sha1msg1
            out[0] = a[0] ^ b[2]; out[1] = a[1] ^ b[3];
            out[2] = a[2] ^ a[0]; out[3] = a[3] ^ a[1];
        } else if (op == 0xCA) {  // sha1msg2
            out[3] = rotl(a[3] ^ b[2], 1);
            out[2] = rotl(a[2] ^ b[1], 1);
            out[1] = rotl(a[1] ^ b[0], 1);
            out[0] = rotl(a[0] ^ out[3], 1);
        } else if (op == 0xCB) {  // sha256rnds2 (wk in xmm0 dwords 0,1)
            uint32_t C = a[3], D = a[2], G = a[1], H = a[0];
            uint32_t A = b[3], B = b[2], E = b[1], F = b[0];
            uint32_t wk[2] = {(uint32_t)lane(ymm[0], 0, 4),
                              (uint32_t)lane(ymm[0], 1, 4)};
            for (int rnd = 0; rnd < 2; ++rnd) {
                uint32_t s1 = rotr(E, 6) ^ rotr(E, 11) ^ rotr(E, 25);
                uint32_t ch = (E & F) ^ (~E & G);
                uint32_t t1 = H + s1 + ch + wk[rnd];
                uint32_t s0 = rotr(A, 2) ^ rotr(A, 13) ^ rotr(A, 22);
                uint32_t maj = (A & B) ^ (A & C) ^ (B & C);
                uint32_t t2 = s0 + maj;
                H = G; G = F; F = E; E = D + t1;
                D = C; C = B; B = A; A = t1 + t2;
            }
            out[0] = F; out[1] = E; out[2] = B; out[3] = A;
        } else if (op == 0xCC) {  // sha256msg1
            auto s0 = [&](uint32_t x) {
                return rotr(x, 7) ^ rotr(x, 18) ^ (x >> 3);
            };
            out[0] = a[0] + s0(a[1]); out[1] = a[1] + s0(a[2]);
            out[2] = a[2] + s0(a[3]); out[3] = a[3] + s0(b[0]);
        } else {  // sha256msg2
            auto s1 = [&](uint32_t x) {
                return rotr(x, 17) ^ rotr(x, 19) ^ (x >> 10);
            };
            out[0] = a[0] + s1(b[2]);
            out[1] = a[1] + s1(b[3]);
            out[2] = a[2] + s1(out[0]);
            out[3] = a[3] + s1(out[1]);
        }
        Vec256 r;
        for (int i = 0; i < 4; ++i) set_lane(r, i, 4, out[i]);
        vec_set_dest(dst, r, false, false);
        return true;
    }
    if (vex && !w && prefix == 0xF2 &&
        (op == 0xCB || op == 0xCC || op == 0xCD)) {
        // SHA512 (VEX.256.F2.W0, register-only; Python
        // _crypto_38): dest is read, rnds2 src1 = vvvv (ABEF),
        // src2 = r/m (WK xmm / msg1 xmm q0 / msg2 ymm q2,q3);
        // msg1/msg2 encode the vvvv field as 1111 (decoded 0).
        if (!L || !rm.is_reg) return false;
        uint64_t dest[4], out[4];
        for (int i = 0; i < 4; ++i) dest[i] = lane(ymm[dst], i, 8);
        auto rotr64 = [](uint64_t x, int n) {
            return (x >> n) | (x << (64 - n));
        };
        if (op == 0xCB) {  // vsha512rnds2
            uint64_t s1v[4], wk[2];
            for (int i = 0; i < 4; ++i) s1v[i] = lane(ymm[src1], i, 8);
            for (int i = 0; i < 2; ++i)
                wk[i] = lane(ymm[rm.where], i, 8);
            uint64_t C = dest[3], D = dest[2], G = dest[1], H = dest[0];
            uint64_t A = s1v[3], B = s1v[2], E = s1v[1], F = s1v[0];
            for (int rnd = 0; rnd < 2; ++rnd) {
                uint64_t s1 = rotr64(E, 14) ^ rotr64(E, 18)
                              ^ rotr64(E, 41);
                uint64_t ch = (E & F) ^ (~E & G);
                uint64_t t1 = H + s1 + ch + wk[rnd];
                uint64_t s0 = rotr64(A, 28) ^ rotr64(A, 34)
                              ^ rotr64(A, 39);
                uint64_t maj = (A & B) ^ (A & C) ^ (B & C);
                uint64_t t2 = s0 + maj;
                H = G; G = F; F = E; E = D + t1;
                D = C; C = B; B = A; A = t1 + t2;
            }
            out[0] = F; out[1] = E; out[2] = B; out[3] = A;
        } else if (c.vvvv != 0) {
            return false;  // vvvv field reserved 1111
        } else if (op == 0xCC) {  // vsha512msg1
            auto s0 = [&](uint64_t x) {
                return rotr64(x, 1) ^ rotr64(x, 8) ^ (x >> 7);
            };
            uint64_t nxt = lane(ymm[rm.where], 0, 8);
            for (int i = 0; i < 4; ++i)
                out[i] = dest[i] + s0(i < 3 ? dest[i + 1] : nxt);
        } else {  // vsha512msg2
            auto s1 = [&](uint64_t x) {
                return rotr64(x, 19) ^ rotr64(x, 61) ^ (x >> 6);
            };
            uint64_t u = lane(ymm[rm.where], 2, 8);
            uint64_t v = lane(ymm[rm.where], 3, 8);
            for (int i = 0; i < 4; ++i) {
                out[i] = dest[i] + s1(u);
                u = v; v = out[i];
            }
        }
        Vec256 r;
        for (int i = 0; i < 4; ++i) set_lane(r, i, 8, out[i]);
        vec_set_dest(dst, r, true, true);
        return true;
    }
    if (vex && !w && op == 0xDA && (prefix == 0 || prefix == 0x66)) {
        // SM3 message expansion (VEX.128.W0 DA, NP=msg1,
        // 66=msg2): dest is read, src1 = vvvv, src2 = r/m128.
        if (L) return false;
        uint32_t dest[4], s1v[4], s2v[4], out[4];
        Vec256 b = vec_src(rm, 16);
        for (int i = 0; i < 4; ++i) {
            dest[i] = (uint32_t)lane(ymm[dst], i, 4);
            s1v[i] = (uint32_t)lane(ymm[src1], i, 4);
            s2v[i] = (uint32_t)lane(b, i, 4);
        }
        auto rol32 = [](uint32_t x, int n) {
            return (x << n) | (x >> (32 - n));
        };
        auto p1 = [&](uint32_t x) {
            return x ^ rol32(x, 15) ^ rol32(x, 23);
        };
        if (prefix == 0) {  // vsm3msg1
            for (int i = 0; i < 4; ++i) {
                uint32_t x = dest[i] ^ s2v[i];
                if (i < 3) x ^= rol32(s1v[i], 15);
                out[i] = p1(x);
            }
        } else {  // vsm3msg2
            uint32_t w0 = 0;
            for (int i = 0; i < 4; ++i) {
                uint32_t x = dest[i] ^ s2v[i] ^ rol32(s1v[i], 7);
                if (i == 0) w0 = x;
                else if (i == 3) x ^= p1(rol32(w0, 15));
                out[i] = x;
            }
        }
        Vec256 r;
        for (int i = 0; i < 4; ++i) set_lane(r, i, 4, out[i]);
        vec_set_dest(dst, r, true, false);
        return true;
    }
    if (vex && !w && op == 0xDA &&
        (prefix == 0xF2 || prefix == 0xF3)) {
        // SM4 vsm4rnds4 (F2) / vsm4key4 (F3), VEX 128/256:
        // dest write-only, src1 = vvvv, src2 = r/m at width.
        Vec256 a = ymm[src1], b = vec_src(rm, width), r;
        sm4_exec(prefix == 0xF3,
                 reinterpret_cast<const uint8_t*>(a.w),
                 reinterpret_cast<const uint8_t*>(b.w),
                 reinterpret_cast<uint8_t*>(r.w), width);
        vec_set_dest(dst, r, true, L);
        return true;
    }
    return false;
}

// PCLMULQDQ/VPCLMULQDQ, aeskeygenassist, sha1rnds4, rorx (0F3A head).
bool X86::crypto_0f3a(int op, const VecCtx& c, const Rm& rm) {
    int prefix = c.prefix;
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;
    bool w = (c.rex >> 3) & 1;
    int dst = rm.reg, src1 = vex ? c.vvvv : dst;
    if (op == 0xDE && prefix == 0x66 && vex) {
        // vsm3rnds2 xmm1, xmm2, xmm3/m128, imm8 (VEX.128.W0;
        // Python _sse_3a): dest holds the unrotated C,D,G,H
        // predecessors in dwords 3,2,1,0 (pre-rotated by
        // 9/9/19/19 here), src1 A,B,E,F, src2 W[j],W[j+1],
        // W[j+4],W[j+5]; imm8 & 0x3E is the round number.
        if (L || w) return false;
        int imm = fetch1() & 0x3E;
        uint32_t dest[4], s1v[4], s2v[4];
        Vec256 b = vec_src(rm, 16);
        for (int i = 0; i < 4; ++i) {
            dest[i] = (uint32_t)lane(ymm[dst], i, 4);
            s1v[i] = (uint32_t)lane(ymm[src1], i, 4);
            s2v[i] = (uint32_t)lane(b, i, 4);
        }
        auto rol32 = [](uint32_t x, int n) {
            n &= 31;
            return (x << n) | (x >> ((32 - n) & 31));
        };
        auto p0 = [&](uint32_t x) {
            return x ^ rol32(x, 9) ^ rol32(x, 17);
        };
        uint32_t A = s1v[3], B = s1v[2], E = s1v[1], F = s1v[0];
        uint32_t C = rol32(dest[3], 9), D = rol32(dest[2], 9);
        uint32_t G = rol32(dest[1], 19), H = rol32(dest[0], 19);
        uint32_t con = rol32(imm < 16 ? 0x79CC4519u : 0x7A879D8Au,
                             imm);
        for (int i = 0; i < 2; ++i) {
            uint32_t s = rol32(A, 12);
            uint32_t ss1 = rol32(s + E + con, 7);
            uint32_t ss2 = ss1 ^ s;
            uint32_t ff = imm < 16 ? (A ^ B ^ C)
                                   : ((A & B) | (A & C) | (B & C));
            uint32_t gg = imm < 16 ? (E ^ F ^ G)
                                   : ((E & F) | (~E & G));
            uint32_t wv = s2v[i];
            uint32_t t1 = ff + D + ss2 + (wv ^ s2v[i + 2]);
            uint32_t t2 = gg + H + ss1 + wv;
            D = C; C = rol32(B, 9); B = A; A = t1;
            H = G; G = rol32(F, 19); F = E; E = p0(t2);
            con = rol32(con, 1);
        }
        Vec256 r;
        set_lane(r, 0, 4, F); set_lane(r, 1, 4, E);
        set_lane(r, 2, 4, B); set_lane(r, 3, 4, A);
        vec_set_dest(dst, r, true, false);
        return true;
    }
    if (op == 0x44 && prefix == 0x66) {  // pclmulqdq / vpclmulqdq imm8
        int imm = fetch1();
        Vec256 a = vex ? ymm[src1] : ymm[dst];
        Vec256 b = vec_src(rm, width), r;
        for (int base = 0; base < width; base += 16) {
            uint64_t av[2], bv[2];
            std::memcpy(av, reinterpret_cast<const uint8_t*>(a.w) + base, 16);
            std::memcpy(bv, reinterpret_cast<const uint8_t*>(b.w) + base, 16);
            uint64_t x = (imm & 0x01) ? av[1] : av[0];
            uint64_t y = (imm & 0x10) ? bv[1] : bv[0];
            uint64_t lo, hi;
            clmul128(x, y, lo, hi);
            uint64_t rv[2] = {lo, hi};
            std::memcpy(reinterpret_cast<uint8_t*>(r.w) + base, rv, 16);
        }
        if (vex) vec_set_dest(dst, r, true, L);
        else vec_set_dest(dst, r, false, false);
        return true;
    }
    if (op == 0xDF && prefix == 0x66 && !vex) {  // aeskeygenassist imm8
        int imm = fetch1();
        const AesTables& t = aes_tables();
        Vec256 src = vec_src(rm, 16);
        auto sub_word = [&](uint32_t word) {
            uint32_t r = 0;
            for (int i = 0; i < 4; ++i)
                r |= (uint32_t)t.sbox[(word >> (8 * i)) & 0xFF] << (8 * i);
            return r;
        };
        auto rot_word = [](uint32_t word) {
            return (word >> 8) | (word << 24);
        };
        uint32_t lo = sub_word((uint32_t)lane(src, 1, 4));
        uint32_t hi = sub_word((uint32_t)lane(src, 3, 4));
        Vec256 r;
        set_lane(r, 0, 4, lo);
        set_lane(r, 1, 4, rot_word(lo) ^ (uint32_t)imm);
        set_lane(r, 2, 4, hi);
        set_lane(r, 3, 4, rot_word(hi) ^ (uint32_t)imm);
        vec_set_dest(dst, r, false, false);
        return true;
    }
    if (op == 0xCC && prefix == 0 && !vex) {  // sha1rnds4 imm8
        int imm = fetch1() & 3;
        uint32_t st[4], msg[4];
        Vec256 b = vec_src(rm, 16);
        for (int i = 0; i < 4; ++i) {
            st[i] = (uint32_t)lane(ymm[dst], i, 4);
            msg[i] = (uint32_t)lane(b, i, 4);
        }
        auto rotl = [](uint32_t x, int n) {
            return (x << n) | (x >> (32 - n));
        };
        uint32_t A = st[3], B = st[2], C = st[1], D = st[0], E = msg[3];
        static const uint32_t kConst[4] = {0x5A827999, 0x6ED9EBA1,
                                           0x8F1BBCDC, 0xCA62C1D6};
        for (int rnd = 0; rnd < 4; ++rnd) {
            uint32_t f;
            if (imm == 0) f = (B & C) | (~B & D);
            else if (imm == 2) f = (B & C) | (B & D) | (C & D);
            else f = B ^ C ^ D;
            uint32_t total = rotl(A, 5) + f + E + kConst[imm] + msg[3 - rnd];
            E = D; D = C; C = rotl(B, 30); B = A; A = total;
        }
        Vec256 r;
        set_lane(r, 0, 4, D); set_lane(r, 1, 4, C);
        set_lane(r, 2, 4, B); set_lane(r, 3, 4, A);
        vec_set_dest(dst, r, false, false);
        return true;
    }
    if (op == 0xF0 && vex && prefix == 0xF2) {  // rorx imm8
        int imm = fetch1();
        int size = w ? 8 : 4, bits = size * 8;
        uint64_t src = rm_get(rm, size, c.rex_present);
        int count = imm & (bits - 1);
        uint64_t result = count
                              ? ((src >> count) |
                                 (src << ((bits - count) % bits))) &
                                    mask_bits(bits)
                              : src;
        set_reg(dst, result, size, c.rex_present);
        return true;
    }
    return false;
}

// AVX-512 mask-register ops, VEX-encoded (Python _exec_kop).  Returns
// false without consuming the ModRM when the encoding is not a k-op.
bool X86::exec_kop(int op, const VecCtx& c) {
    int prefix = c.prefix;
    bool w = (c.rex >> 3) & 1;
    auto decode = [&]() {
        int imm_len = (c.map == 3 && op >= 0x30 && op <= 0x33) ? 1 : 0;
        return decode_modrm((c.rex >> 2) & 1, (c.rex >> 1) & 1, c.rex & 1,
                            c.seg_base, c.addr32, imm_len);
    };
    if (c.map == 3 && op >= 0x30 && op <= 0x33 && prefix == 0x66) {
        // kshiftr (30/31) / kshiftl (32/33) imm8
        int width;
        if (op == 0x30 || op == 0x32) width = w ? 16 : 8;
        else width = w ? 64 : 32;
        Rm rm = decode();
        int imm = fetch1();
        if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
        uint64_t src = k[rm.where & 7] & mask_bits(width);
        uint64_t result;
        if (op == 0x32 || op == 0x33)
            result = imm < width ? (src << imm) & mask_bits(width) : 0;
        else
            result = imm < width ? src >> imm : 0;
        k[rm.reg & 7] = result;
        return true;
    }
    if (c.map != 1) return false;
    switch (op) {
        case 0x41: case 0x42: case 0x44: case 0x45: case 0x46: case 0x47:
        case 0x4A: case 0x4B: case 0x90: case 0x91: case 0x92: case 0x93:
        case 0x98: case 0x99:
            break;
        default:
            return false;
    }
    int width;
    if ((op == 0x92 || op == 0x93) && prefix == 0xF2)
        width = w ? 64 : 32;          // kmovd/kmovq GPR forms
    else if (prefix == 0 || prefix == 0x66)
        width = prefix == 0x66 ? (w ? 32 : 8) : (w ? 64 : 16);
    else
        return false;
    uint64_t mask = mask_bits(width);
    Rm rm = decode();
    int dest_k = rm.reg & 7;
    if (op == 0x41 || op == 0x42 || op == 0x45 || op == 0x46 ||
        op == 0x47 || op == 0x4A || op == 0x4B) {
        if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
        uint64_t a = k[c.vvvv & 7] & mask, b = k[rm.where & 7] & mask, r;
        switch (op) {
            case 0x41: r = a & b; break;          // kand
            case 0x42: r = ~a & b; break;         // kandn
            case 0x45: r = a | b; break;          // kor
            case 0x46: r = ~(a ^ b); break;       // kxnor
            case 0x47: r = a ^ b; break;          // kxor
            case 0x4A: r = a + b; break;          // kadd
            default:                              // kunpck (0x4B)
                r = (a & mask_bits(width / 2)) |
                    ((b & mask_bits(width / 2)) << (width / 2));
                break;
        }
        k[dest_k] = r & mask;
        return true;
    }
    if (op == 0x44) {  // knot
        if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
        k[dest_k] = ~k[rm.where & 7] & mask;
        return true;
    }
    if (op == 0x98 || op == 0x99) {  // kortest / ktest
        if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
        uint64_t a = k[dest_k] & mask, b = k[rm.where & 7] & mask;
        if (op == 0x98) {
            zf = (a | b) == 0;
            cf = (a | b) == mask;
        } else {
            zf = (a & b) == 0;
            cf = (a & ~b & mask) == 0;
        }
        sf = of = pf = af = false;
        return true;
    }
    if (op == 0x90) {  // kmov k, r/m
        k[dest_k] = rm.is_reg ? k[rm.where & 7] & mask
                              : read_int(rm.where, width / 8) & mask;
        return true;
    }
    if (op == 0x91) {  // kmov m, k
        if (rm.is_reg) return false;
        write_int(rm.where, k[dest_k] & mask, width / 8);
        return true;
    }
    if (op == 0x92) {  // kmov k, r32/64
        if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
        int size = width == 64 ? 8 : 4;
        k[dest_k] = get_reg((int)rm.where, size, true) & mask;
        return true;
    }
    // 0x93 kmov r32/64, k
    if (!rm.is_reg) throw UnsupportedOpcode(op, c.start, "k-op mem form");
    int size = width == 64 ? 8 : 4;
    set_reg(rm.reg, k[rm.where & 7] & mask, size, true);
    return true;
}

// AVX2 gather (Python _exec_gather_vex); caller checked map/op/prefix.
bool X86::exec_gather_vex(int op, const VecCtx& c) {
    int width = c.L ? 256 : 128;
    // VSIB decode inline (needs fetch/read of member state)
    int modrm = fetch1();
    int mod = modrm >> 6, regf = (modrm >> 3) & 7, rm = modrm & 7;
    int ridx = regf | (((c.rex >> 2) & 1) << 3);
    if (mod == 3) throw UnsupportedOpcode(modrm, rip, "VSIB mod=3");
    if (rm != 4) throw UnsupportedOpcode(modrm, rip, "VSIB without SIB");
    int sib = fetch1();
    int scale = 1 << (sib >> 6);
    int index_reg = ((sib >> 3) & 7) | (((c.rex >> 1) & 1) << 3);
    int base_reg = (sib & 7) | ((c.rex & 1) << 3);
    uint64_t base;
    if (mod == 0 && (sib & 7) == 5) {
        int64_t disp = (int64_t)fetch_int(4, true);
        base = rip + (uint64_t)disp;
    } else {
        base = reg[base_reg];
        if (mod == 1) base += fetch_int(1, true);
        else if (mod == 2) base += fetch_int(4, true);
    }
    if (c.addr32) base &= 0xFFFFFFFFull;
    base += c.seg_base;
    bool w = (c.rex >> 3) & 1;
    int index_bits = (op == 0x91 || op == 0x93) ? 64 : 32;
    int elem_bits = w ? 64 : 32;
    int count = width / std::max(index_bits, elem_bits);
    Vec512 idxv, maskv, outv;
    std::memcpy(idxv.w, ymm[index_reg].w, width / 8);
    std::memcpy(maskv.w, ymm[c.vvvv].w, width / 8);
    std::memcpy(outv.w, ymm[ridx].w, width / 8);
    for (int i = 0; i < count; ++i) {
        uint64_t m = gl(maskv, i, elem_bits);
        if ((m >> (elem_bits - 1)) & 1) {
            int64_t idx = gls(idxv, i, index_bits);
            uint64_t addr = base + (uint64_t)(idx * scale);
            sl(outv, i, elem_bits, read_int(addr, elem_bits / 8));
        }
    }
    if (width == 256) {
        std::memcpy(ymm[ridx].w, outv.w, 32);
    } else {
        ymm[ridx] = Vec256{};
        ymm[ridx].w[0] = outv.w[0];
        ymm[ridx].w[1] = outv.w[1];
    }
    ymm[c.vvvv] = Vec256{};  // mask register is cleared
    return true;
}

// ---------------- EVEX / AVX-512 ----------------
Vec512 X86::evex_src2(const EvexCtx& c, int width_bits) const {
    int width = width_bits < 0 ? c.width : width_bits;
    Vec512 r;
    if (c.broadcast && !c.is_reg) {
        int elem;
        if (c.u && c.map == 0x38 && (c.pp == 2 || c.pp == 3) &&
            (c.op == 0x56 || c.op == 0x57 || c.op == 0xD6 ||
             c.op == 0xD7))
            elem = 32;                  // complex pair broadcast
        else if (c.u || (c.map == 0x3A && (c.pp == 0 || c.pp == 2) &&
                         (c.op == 0x08 || c.op == 0x0A || c.op == 0x26 ||
                          c.op == 0x27 || c.op == 0x52 || c.op == 0x53 ||
                          c.op == 0x56 || c.op == 0x57 || c.op == 0x66 ||
                          c.op == 0x67 || c.op == 0xC2)))
            elem = 16;                  // FP16 element broadcast
        else
            elem = c.w ? 64 : 32;
        uint64_t v = read_int(c.rmv, elem / 8);
        for (int i = 0; i < width / elem; ++i) sl(r, i, elem, v);
        return r;
    }
    if (c.is_reg) {
        r = zmm[c.rmv];
        return and512(r, mask512(width));
    }
    read(c.rmv, reinterpret_cast<uint8_t*>(r.w), width / 8);
    return r;
}
Vec512 X86::evex_src1(const EvexCtx& c, int width_bits) const {
    int width = width_bits < 0 ? c.width : width_bits;
    return and512(zmm[c.src1], mask512(width));
}
Vec512 X86::evex_dest_old(const EvexCtx& c, int width_bits) const {
    int width = width_bits < 0 ? c.width : width_bits;
    return and512(zmm[c.ridx], mask512(width));
}
void X86::evex_set_dest(EvexCtx& c, const Vec512& v, int lane_bits,
                        int width_bits) {
    int width = width_bits < 0 ? c.width : width_bits;
    Vec512 out;
    if (c.mask) {
        Vec512 old = evex_dest_old(c, width);
        uint64_t kbits = k[c.mask];
        for (int i = 0; i < width / lane_bits; ++i) {
            if ((kbits >> i) & 1) sl(out, i, lane_bits, gl(v, i, lane_bits));
            else if (!c.zeroing) sl(out, i, lane_bits, gl(old, i, lane_bits));
        }
    } else {
        out = and512(v, mask512(width));
    }
    zmm[c.ridx] = out;  // bits above width zeroed
}
void X86::evex_set_dest_k(EvexCtx& c, uint64_t bits) {
    if (c.mask) bits &= k[c.mask];
    k[c.ridx & 7] = bits;
}
void X86::evex_scalar_dest(EvexCtx& c, uint64_t low_val, bool pd) {
    int lane = pd ? 64 : 32;
    Vec512 base = evex_src1(c, 128);
    uint64_t low;
    if (c.mask && !(k[c.mask] & 1))
        low = c.zeroing ? 0 : gl(base, 0, lane);
    else
        low = low_val & mask_bits(lane);
    sl(base, 0, lane, low);
    zmm[c.ridx] = and512(base, mask512(128));
}
void X86::evex_scalar_dest16(EvexCtx& c, uint64_t low_val,
                             const Vec512* base_in) {
    Vec512 base = base_in ? *base_in : evex_src1(c, 128);
    uint64_t low;
    if (c.mask && !(k[c.mask] & 1))
        low = c.zeroing ? 0 : gl(base, 0, 16);
    else
        low = low_val & 0xFFFF;
    sl(base, 0, 16, low);
    zmm[c.ridx] = and512(base, mask512(128));
}
void X86::evex_scalar_dest32(EvexCtx& c, uint64_t low_val) {
    Vec512 base = evex_src1(c, 128);
    uint64_t low;
    if (c.mask && !(k[c.mask] & 1))
        low = c.zeroing ? 0 : gl(base, 0, 32);
    else
        low = low_val & 0xFFFFFFFFull;
    sl(base, 0, 32, low);
    zmm[c.ridx] = and512(base, mask512(128));
}


// ---- VNNI / BF16 shared cores (EVEX and VEX forms; Python
// _vnni_dot / _bf16_dot / _f32_to_bf16) -------------------------------
Vec512 vnni_dot(const Vec512& acc, const Vec512& src1, const Vec512& src2,
                int width, int kind, bool saturate) {
    Vec512 r;
    for (int i = 0; i < width / 32; ++i) {
        int64_t dot = 0;
        if (kind == VN_WSSD) {
            for (int j = 0; j < 2; ++j)
                dot += gls(src1, 2 * i + j, 16) * gls(src2, 2 * i + j, 16);
        } else {
            bool a_signed = kind == VN_BSSD || kind == VN_BSUD;
            bool b_signed = kind == VN_BUSD || kind == VN_BSSD;
            for (int j = 0; j < 4; ++j) {
                int64_t x = a_signed ? gls(src1, 4 * i + j, 8)
                                     : (int64_t)gl(src1, 4 * i + j, 8);
                int64_t y = b_signed ? gls(src2, 4 * i + j, 8)
                                     : (int64_t)gl(src2, 4 * i + j, 8);
                dot += x * y;
            }
        }
        int64_t v = gls(acc, i, 32) + dot;
        if (saturate) v = clampi(v, -(1ll << 31), (1ll << 31) - 1);
        sl(r, i, 32, (uint64_t)v & 0xFFFFFFFFull);
    }
    return r;
}
uint16_t f32_to_bf16(uint32_t bits) {
    if ((bits & 0x7F800000u) == 0x7F800000u && (bits & 0x007FFFFFu))
        return (uint16_t)(((bits >> 16) | 0x0040u) & 0xFFFFu);
    uint32_t rounded = bits + 0x7FFFu + ((bits >> 16) & 1u);
    return (uint16_t)(rounded >> 16);
}
// Exact sum of acc(f32) + bf16*bf16 + bf16*bf16 rounded once to f32
// (RNE, subnormals), mirroring Python's Fraction path in _bf16_dot.
// Terms are sparse (mantissas <= 24 bits, exponent spread <= ~520),
// so a small sign-magnitude big integer scaled by 2^emin is exact.
struct ExactTerm { int sign; uint64_t mant; int exp; };  // sign*mant*2^exp
uint32_t bf16_dot_lane(uint32_t acc_bits, uint16_t a0, uint16_t b0,
                       uint16_t a1, uint16_t b1) {
    auto bf16_val = [](uint16_t h, int& sign, uint64_t& mant, int& exp,
                       bool& finite) {
        sign = (h >> 15) & 1 ? -1 : 1;
        int e = (h >> 7) & 0xFF, f = h & 0x7F;
        finite = e != 0xFF;
        if (e == 0) { mant = f; exp = -133; }        // subnormal bf16
        else { mant = 0x80u | f; exp = e - 134; }
        if (mant == 0) sign = 1;
    };
    double acc = (double)f32_of(acc_bits);
    double fa[2], fb[2];
    uint16_t as[2] = {a0, a1}, bs[2] = {b0, b1};
    for (int j = 0; j < 2; ++j) {
        fa[j] = (double)f32_of((uint32_t)as[j] << 16);
        fb[j] = (double)f32_of((uint32_t)bs[j] << 16);
    }
    // Python: exact Fraction path while everything is finite; a
    // non-finite operand switches to sequential double addition on
    // the original acc (earlier exact products are dropped there).
    bool exact = std::isfinite(acc);
    double total = acc;
    ExactTerm terms[3];
    int nterms = 0;
    if (exact) {
        int e = (int)((acc_bits >> 23) & 0xFF);
        uint64_t mant = acc_bits & 0x7FFFFFu;
        if (e == 0) { terms[nterms] = {(acc_bits >> 31) ? -1 : 1, mant, -149}; }
        else terms[nterms] = {(acc_bits >> 31) ? -1 : 1, mant | 0x800000u,
                              e - 150};
        ++nterms;
    }
    for (int j = 0; j < 2; ++j) {
        if (!exact || !std::isfinite(fa[j]) || !std::isfinite(fb[j])) {
            total = total + fa[j] * fb[j];
            exact = false;
        } else {
            int sa, sb; uint64_t ma, mb; int ea, eb; bool fin;
            bf16_val(as[j], sa, ma, ea, fin);
            bf16_val(bs[j], sb, mb, eb, fin);
            terms[nterms++] = {sa * sb, ma * mb, ea + eb};
        }
    }
    if (!exact) return bits_of((float)total);
    int emin = terms[0].exp;
    for (int i = 1; i < nterms; ++i) emin = std::min(emin, terms[i].exp);
    // sign-magnitude big integer, little-endian 32-bit words
    const int NW = 24;
    uint32_t mag[NW] = {};
    int sign = 1;
    for (int i = 0; i < nterms; ++i) {
        if (terms[i].mant == 0) continue;
        uint32_t t[NW] = {};
        int shift = terms[i].exp - emin;
        int word = shift / 32, bit = shift % 32;
        uint64_t lo = terms[i].mant << bit;
        uint64_t hi = bit ? terms[i].mant >> (64 - bit) : 0;
        // place 128-bit (hi:lo) at word offset
        uint64_t parts[4] = {lo & 0xFFFFFFFFull, lo >> 32,
                             hi & 0xFFFFFFFFull, hi >> 32};
        for (int q = 0; q < 4; ++q)
            if (word + q < NW) t[word + q] = (uint32_t)parts[q];
        auto cmp_mag = [&]() {
            for (int q = NW - 1; q >= 0; --q)
                if (mag[q] != t[q]) return mag[q] > t[q] ? 1 : -1;
            return 0;
        };
        bool mag_zero = true;
        for (int q = 0; q < NW; ++q) mag_zero &= mag[q] == 0;
        if (mag_zero) {
            std::memcpy(mag, t, sizeof(mag));
            sign = terms[i].sign;
        } else if (sign == terms[i].sign) {
            uint64_t carry = 0;
            for (int q = 0; q < NW; ++q) {
                uint64_t v = (uint64_t)mag[q] + t[q] + carry;
                mag[q] = (uint32_t)v; carry = v >> 32;
            }
        } else if (cmp_mag() >= 0) {
            int64_t borrow = 0;
            for (int q = 0; q < NW; ++q) {
                int64_t v = (int64_t)mag[q] - t[q] - borrow;
                mag[q] = (uint32_t)v; borrow = v < 0 ? 1 : 0;
            }
        } else {
            int64_t borrow = 0;
            for (int q = 0; q < NW; ++q) {
                int64_t v = (int64_t)t[q] - mag[q] - borrow;
                mag[q] = (uint32_t)v; borrow = v < 0 ? 1 : 0;
            }
            sign = terms[i].sign;
        }
    }
    int top = -1;
    for (int q = NW - 1; q >= 0; --q)
        if (mag[q]) { top = q * 32 + 31 - __builtin_clz(mag[q]); break; }
    if (top < 0) return 0;  // exact zero -> +0 (Python Fraction path)
    int e = top + emin;     // floor(log2 |value|)
    if (e > 127) return (sign < 0 ? 0x80000000u : 0u) | 0x7F800000u;
    int quantum = e >= -126 ? e - 23 : -149;
    int shift = quantum - emin;  // drop this many low bits, RNE
    uint64_t kept = 0;
    if (shift <= 0) {
        for (int q = 0; q < NW; ++q)
            kept |= (uint64_t)mag[q] << (q * 32 - shift);
    } else {
        for (int q = 0; q < NW; ++q) {
            int pos = q * 32 - shift;
            if (pos >= 0 && pos < 64) kept |= (uint64_t)mag[q] << pos;
            else if (pos < 0 && pos > -32)
                kept |= (uint64_t)mag[q] >> (-pos);
        }
        // dropped bits: guard = bit shift-1, sticky = any below
        auto bit_at = [&](int i) {
            return i >= 0 && i < NW * 32 && ((mag[i / 32] >> (i % 32)) & 1);
        };
        bool guard = bit_at(shift - 1), sticky = false;
        for (int i = 0; i < shift - 1; ++i) sticky |= bit_at(i);
        if (guard && (sticky || (kept & 1))) ++kept;
    }
    uint32_t sign_bit = sign < 0 ? 0x80000000u : 0u;
    if (e >= -126) {
        if (kept >> 24) { kept >>= 1; ++e; }
        if (e > 127) return sign_bit | 0x7F800000u;
        return sign_bit | ((uint32_t)(e + 127) << 23) |
               (uint32_t)(kept & 0x7FFFFFu);
    }
    if (kept >> 23)  // rounded up to smallest normal
        return sign_bit | (1u << 23);
    return sign_bit | (uint32_t)kept;
}
Vec512 bf16_dot(const Vec512& acc, const Vec512& src1, const Vec512& src2,
                int width) {
    Vec512 r;
    for (int i = 0; i < width / 32; ++i)
        sl(r, i, 32,
           bf16_dot_lane((uint32_t)gl(acc, i, 32),
                         (uint16_t)gl(src1, 2 * i, 16),
                         (uint16_t)gl(src2, 2 * i, 16),
                         (uint16_t)gl(src1, 2 * i + 1, 16),
                         (uint16_t)gl(src2, 2 * i + 1, 16)));
    return r;
}

// ---- AMX-TILE/INT8/BF16 (mirror of Python _exec_amx) -----------------
namespace {
// Exact FP32 rounding of a sum of signed terms (sign*mant*2^exp),
// RNE with FTZ on a denormal result: the TDPBF16PS accumulate
// step.  Same sign-magnitude big-integer approach as
// bf16_dot_lane above, generalised to the two-term sums here.
struct AmxTerm { int sign; uint64_t mant; int exp; };
uint32_t amx_exact_f32(const AmxTerm* terms, int nterms,
                       bool neg_zero) {
    const int NW = 24;
    int emin = terms[0].exp;
    for (int i = 1; i < nterms; ++i)
        emin = std::min(emin, terms[i].exp);
    uint32_t mag[NW] = {};
    int sign = 1;
    for (int i = 0; i < nterms; ++i) {
        if (terms[i].mant == 0) continue;
        uint32_t t[NW] = {};
        int shift = terms[i].exp - emin;
        int word = shift / 32, bit = shift % 32;
        uint64_t lo = terms[i].mant << bit;
        uint64_t hi = bit ? terms[i].mant >> (64 - bit) : 0;
        uint64_t parts[4] = {lo & 0xFFFFFFFFull, lo >> 32,
                             hi & 0xFFFFFFFFull, hi >> 32};
        for (int q = 0; q < 4; ++q)
            if (word + q < NW) t[word + q] = (uint32_t)parts[q];
        auto cmp_mag = [&]() {
            for (int q = NW - 1; q >= 0; --q)
                if (mag[q] != t[q]) return mag[q] > t[q] ? 1 : -1;
            return 0;
        };
        bool mag_zero = true;
        for (int q = 0; q < NW; ++q) mag_zero &= mag[q] == 0;
        if (mag_zero) {
            std::memcpy(mag, t, sizeof(mag));
            sign = terms[i].sign;
        } else if (sign == terms[i].sign) {
            uint64_t carry = 0;
            for (int q = 0; q < NW; ++q) {
                uint64_t v = (uint64_t)mag[q] + t[q] + carry;
                mag[q] = (uint32_t)v; carry = v >> 32;
            }
        } else if (cmp_mag() >= 0) {
            int64_t borrow = 0;
            for (int q = 0; q < NW; ++q) {
                int64_t v = (int64_t)mag[q] - t[q] - borrow;
                mag[q] = (uint32_t)v; borrow = v < 0 ? 1 : 0;
            }
        } else {
            int64_t borrow = 0;
            for (int q = 0; q < NW; ++q) {
                int64_t v = (int64_t)t[q] - mag[q] - borrow;
                mag[q] = (uint32_t)v; borrow = v < 0 ? 1 : 0;
            }
            sign = terms[i].sign;
        }
    }
    int top = -1;
    for (int q = NW - 1; q >= 0; --q)
        if (mag[q]) { top = q * 32 + 31 - __builtin_clz(mag[q]); break; }
    uint32_t sign_bit = sign < 0 ? 0x80000000u : 0u;
    if (top < 0) return neg_zero ? 0x80000000u : 0u;
    int e = top + emin;
    if (e > 127) return sign_bit | 0x7F800000u;
    if (e < -127) return sign_bit;  // FTZ: below half of the
                                    // smallest normal -> 0
    // e == -127 can still round up to the smallest normal,
    // which FTZ keeps; a denormal kept value flushes below.
    int quantum = e >= -126 ? e - 23 : -149;
    int shift = quantum - emin;
    uint64_t kept = 0;
    if (shift <= 0) {
        for (int q = 0; q < NW; ++q)
            kept |= (uint64_t)mag[q] << (q * 32 - shift);
    } else {
        for (int q = 0; q < NW; ++q) {
            int pos = q * 32 - shift;
            if (pos >= 0 && pos < 64) kept |= (uint64_t)mag[q] << pos;
            else if (pos < 0 && pos > -32)
                kept |= (uint64_t)mag[q] >> (-pos);
        }
        auto bit_at = [&](int i) {
            return i >= 0 && i < NW * 32 &&
                   ((mag[i / 32] >> (i % 32)) & 1);
        };
        bool guard = bit_at(shift - 1), sticky = false;
        for (int i = 0; i < shift - 1; ++i) sticky |= bit_at(i);
        if (guard && (sticky || (kept & 1))) ++kept;
    }
    if (e < -126)  // subnormal quantum: only the round-up to
        return kept >> 23 ? sign_bit | (1u << 23) : sign_bit;
    if (kept >> 24) { kept >>= 1; ++e; }
    if (e > 127) return sign_bit | 0x7F800000u;
    return sign_bit | ((uint32_t)(e + 127) << 23) |
           (uint32_t)(kept & 0x7FFFFFu);
}
// FP32 bits -> term with DAZ (denormal counts as signed zero).
// Caller handles NaN/inf first.
AmxTerm amx_f32_term(uint32_t bits) {
    int sign = (bits >> 31) ? -1 : 1;
    int e = (bits >> 23) & 0xFF;
    uint64_t mant = bits & 0x7FFFFFu;
    if (e == 0) return {sign, 0, 0};          // zero / DAZ
    return {sign, mant | 0x800000u, e - 150};
}
bool amx_is_nan(uint32_t bits) {
    return (bits & 0x7F800000u) == 0x7F800000u &&
           (bits & 0x7FFFFFu) != 0;
}
bool amx_is_inf(uint32_t bits) {
    return (bits & 0x7FFFFFFFu) == 0x7F800000u;
}
bool amx_is_zero_daz(uint32_t bits) {  // zero or denormal (DAZ)
    return (bits & 0x7F800000u) == 0;
}
uint32_t amx_f32_add(uint32_t x, uint32_t y) {
    if (amx_is_nan(x)) return x | 0x400000u;
    if (amx_is_nan(y)) return y | 0x400000u;
    if (amx_is_inf(x) || amx_is_inf(y)) {
        if (amx_is_inf(x) && amx_is_inf(y) &&
            ((x ^ y) & 0x80000000u)) return 0xFFC00000u;
        return amx_is_inf(x) ? x : y;
    }
    AmxTerm terms[2] = {amx_f32_term(x), amx_f32_term(y)};
    bool neg_zero = amx_is_zero_daz(x) && amx_is_zero_daz(y) &&
                    (x & 0x80000000u) && (y & 0x80000000u);
    return amx_exact_f32(terms, 2, neg_zero);
}
uint32_t amx_bf16_fma(uint32_t acc, uint16_t a16, uint16_t b16) {
    uint32_t a = (uint32_t)a16 << 16, b = (uint32_t)b16 << 16;
    if (amx_is_nan(a)) return a | 0x400000u;
    if (amx_is_nan(b)) return b | 0x400000u;
    if (amx_is_nan(acc)) return acc | 0x400000u;
    bool prod_neg = ((a ^ b) & 0x80000000u) != 0;
    if (amx_is_inf(a) || amx_is_inf(b)) {
        if (amx_is_zero_daz(a) || amx_is_zero_daz(b))
            return 0xFFC00000u;
        if (amx_is_inf(acc) &&
            ((acc & 0x80000000u) != 0) != prod_neg)
            return 0xFFC00000u;
        return prod_neg ? 0xFF800000u : 0x7F800000u;
    }
    if (amx_is_inf(acc)) return acc;
    AmxTerm ta = amx_f32_term(a), tb = amx_f32_term(b);
    AmxTerm terms[2] = {amx_f32_term(acc),
                        {prod_neg ? -1 : 1, ta.mant * tb.mant,
                         ta.exp + tb.exp}};
    bool neg_zero = amx_is_zero_daz(acc) &&
                    (amx_is_zero_daz(a) || amx_is_zero_daz(b)) &&
                    (acc & 0x80000000u) && prod_neg;
    return amx_exact_f32(terms, 2, neg_zero);
}
}  // namespace

std::array<uint8_t, 64> X86::tile_cfg_bytes() const {
    std::array<uint8_t, 64> buf{};
    if (tile_palette == 0) return buf;
    buf[0] = (uint8_t)tile_palette;
    buf[1] = (uint8_t)tile_start_row;
    for (int i = 0; i < 8; ++i) {
        uint16_t c = (uint16_t)tile_colsb[i];
        std::memcpy(buf.data() + 16 + 2 * i, &c, 2);
        buf[48 + i] = (uint8_t)tile_rows[i];
    }
    return buf;
}
void X86::tile_cfg_parse(const uint8_t* buf, uint64_t start,
                         int& palette, int& start_row,
                         int rows[8], int colsb[8]) const {
    palette = buf[0];
    if (palette == 0) {
        start_row = 0;
        for (int i = 0; i < 8; ++i) rows[i] = colsb[i] = 0;
        return;
    }
    bool bad = palette != 1;
    for (int i = 2; i < 16; ++i) bad |= buf[i] != 0;
    for (int i = 32; i < 48; ++i) bad |= buf[i] != 0;
    for (int i = 56; i < 64; ++i) bad |= buf[i] != 0;
    if (bad) throw Trap("gp", start);
    start_row = buf[1];
    for (int i = 0; i < 8; ++i) {
        uint16_t c;
        std::memcpy(&c, buf + 16 + 2 * i, 2);
        colsb[i] = c;
        rows[i] = buf[48 + i];
        if (rows[i] > 16 || colsb[i] > 64 ||
            (rows[i] == 0) != (colsb[i] == 0))
            throw Trap("gp", start);
    }
}
bool X86::exec_amx(int op, const VecCtx& c) {
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1;
    int b_bit = c.rex & 1, w_bit = (c.rex >> 3) & 1;
    // kind: 0 cfg, 1 stcfg, 2 zero, 3 load, 4 store, 5 bf16,
    // 6..9 int8 buud/busd/bsud/bssd; -1 = not an AMX form here
    int kind = -1;
    if (op == 0x49)
        kind = c.prefix == 0 ? 0 : c.prefix == 0x66 ? 1
               : c.prefix == 0xF2 ? 2 : -1;
    else if (op == 0x4B)
        kind = c.prefix == 0xF2 || c.prefix == 0x66 ? 3
               : c.prefix == 0xF3 ? 4 : -1;
    else if (op == 0x5C)
        kind = c.prefix == 0xF3 ? 5 : -1;
    else
        kind = c.prefix == 0 ? 6 : c.prefix == 0x66 ? 7
               : c.prefix == 0xF3 ? 8 : 9;
    if (kind < 0) return false;
    if (c.L || w_bit || r_bit) throw Trap("ud", c.start);
    auto check_data = [&]() {
        if (xfd & (1ull << 18)) {
            xfd_err |= 1ull << 18;
            throw Trap("nm", c.start);
        }
    };
    auto valid = [&](int t, bool colsb_dword) {
        if (tile_palette != 1 || tile_rows[t] == 0)
            throw Trap("ud", c.start);
        if (colsb_dword && tile_colsb[t] % 4)
            throw Trap("ud", c.start);
    };
    if (kind >= 5) {  // TDP*: dest=reg, src1=rm, src2=vvvv
        Rm rm = decode_modrm(r_bit, x_bit, b_bit, 0, false);
        if (!rm.is_reg) throw Trap("ud", c.start);
        int dest = rm.reg, src1 = (int)rm.where, src2 = c.vvvv;
        if (dest == src1 || dest == src2 || src1 == src2)
            throw Trap("ud", c.start);
        valid(dest, false); valid(src1, false); valid(src2, false);
        if (tile_rows[src1] != tile_rows[dest] ||
            tile_colsb[src1] % 4 ||
            tile_colsb[src1] / 4 != tile_rows[src2] ||
            tile_colsb[src2] != tile_colsb[dest] ||
            tile_colsb[dest] % 4)
            throw Trap("ud", c.start);
        check_data();
        int m_rows = tile_rows[dest];
        int k_groups = tile_colsb[src1] / 4;
        int n_dwords = tile_colsb[dest] / 4;
        uint8_t out[16][64] = {};
        for (int m = 0; m < m_rows; ++m) {
            for (int n = 0; n < n_dwords; ++n) {
                uint32_t result;
                if (kind == 5) {  // TDPBF16PS partial sums
                    uint32_t temp[2] = {0, 0};
                    for (int k = 0; k < k_groups; ++k) {
                        uint32_t ad, bd;
                        std::memcpy(&ad, tmm[src1] + m * 64 + 4 * k, 4);
                        std::memcpy(&bd, tmm[src2] + k * 64 + 4 * n, 4);
                        for (int half = 0; half < 2; ++half)
                            temp[half] = amx_bf16_fma(
                                temp[half],
                                (uint16_t)(ad >> (16 * half)),
                                (uint16_t)(bd >> (16 * half)));
                    }
                    uint32_t acc;
                    std::memcpy(&acc, tmm[dest] + m * 64 + 4 * n, 4);
                    result = amx_f32_add(
                        acc, amx_f32_add(temp[0], temp[1]));
                } else {
                    bool a_signed = kind == 9 || kind == 8;
                    bool b_signed = kind == 9 || kind == 7;
                    int32_t total;
                    std::memcpy(&total, tmm[dest] + m * 64 + 4 * n, 4);
                    int64_t sum = total;
                    for (int k = 0; k < k_groups; ++k)
                        for (int j = 0; j < 4; ++j) {
                            int av = tmm[src1][m * 64 + 4 * k + j];
                            int bv = tmm[src2][k * 64 + 4 * n + j];
                            if (a_signed && av >= 128) av -= 256;
                            if (b_signed && bv >= 128) bv -= 256;
                            sum += av * bv;
                        }
                    result = (uint32_t)sum;
                }
                std::memcpy(out[m] + 4 * n, &result, 4);
            }
        }
        std::memcpy(tmm[dest], out, 1024);
        tile_start_row = 0;
        return true;
    }
    if (c.vvvv != 0) throw Trap("ud", c.start);  // vvvv must be 1111b
    if (kind == 3 || kind == 4) {  // TILELOADD/T1, TILESTORED
        int modrm = fetch1();
        int mod = modrm >> 6, regf = (modrm >> 3) & 7, rmf = modrm & 7;
        if (mod == 3 || rmf != 4) throw Trap("ud", c.start);
        int sib = fetch1();
        int scale = sib >> 6, index = (sib >> 3) & 7, base = sib & 7;
        uint64_t stride = 0;
        if (!(index == 4 && !x_bit))
            stride = reg[index | (x_bit << 3)] << scale;
        uint64_t membegin;
        if (base == 5 && mod == 0)
            membegin = (uint64_t)(int64_t)(int32_t)fetch_int(4, true);
        else {
            membegin = reg[base | (b_bit << 3)];
            if (mod == 1)
                membegin += (int64_t)(int8_t)fetch_int(1, true);
            else if (mod == 2)
                membegin += (int64_t)(int32_t)fetch_int(4, true);
        }
        membegin += c.seg_base;
        if (c.addr32) membegin &= 0xFFFFFFFFull;
        int t = regf;
        valid(t, true);
        int rows = tile_rows[t], colsb = tile_colsb[t];
        if (tile_start_row >= rows) throw Trap("ud", c.start);
        check_data();
        int first = tile_start_row;
        if (kind == 3)
            for (int r = first; r < 16; ++r)
                std::memset(tmm[t] + r * 64, 0, 64);
        for (int r = first; r < rows; ++r) {
            uint64_t addr = membegin + (uint64_t)r * stride;
            try {
                if (kind == 4)
                    write(addr, tmm[t] + r * 64, colsb);
                else {
                    auto data = read(addr, colsb);
                    std::memcpy(tmm[t] + r * 64, data.data(), colsb);
                }
            } catch (GuestMemoryError&) {
                tile_start_row = r;  // restart row on fault
                throw;
            }
        }
        tile_start_row = 0;
        return true;
    }
    // 0F38 49: LDTILECFG/STTILECFG/TILERELEASE/TILEZERO
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32);
    if (kind == 2) {  // TILEZERO
        if (!rm.is_reg || rm.where != 0) throw Trap("ud", c.start);
        valid(rm.reg, false);
        check_data();
        std::memset(tmm[rm.reg], 0, 1024);
        tile_start_row = 0;
        return true;
    }
    if (rm.is_reg) {
        if (kind == 0 && rm.reg == 0 && rm.where == 0) {
            tile_palette = 0;  // TILERELEASE (never #NM)
            tile_start_row = 0;
            std::memset(tile_rows, 0, sizeof(tile_rows));
            std::memset(tile_colsb, 0, sizeof(tile_colsb));
            std::memset(tmm, 0, sizeof(tmm));
            return true;
        }
        throw Trap("ud", c.start);
    }
    if (rm.reg != 0) throw Trap("ud", c.start);
    if (kind == 0) {  // LDTILECFG (never #NM)
        auto buf = read(rm.where, 64);
        tile_cfg_parse(buf.data(), c.start, tile_palette,
                       tile_start_row, tile_rows, tile_colsb);
        std::memset(tmm, 0, sizeof(tmm));
    } else {          // STTILECFG (never #NM)
        auto buf = tile_cfg_bytes();
        write(rm.where, buf.data(), 64);
    }
    return true;
}

void X86::exec_evex(uint64_t start, uint64_t seg_base, bool addr32) {
    sync_zmm_in();
    // RAII-free mirror of Python try/finally sync_zmm_out
    struct SyncOut {
        X86& cpu;
        ~SyncOut() { cpu.sync_zmm_out(); }
    } sync{*this};
    int p0 = fetch1(), p1 = fetch1(), p2 = fetch1();
    int r_ext = ((p0 & 0x80) ? 0 : 8) | ((p0 & 0x10) ? 0 : 16);
    int x_ext = (p0 & 0x40) ? 0 : 8;
    int b_ext = (p0 & 0x20) ? 0 : 8;
    bool u_bit = (p0 & 0x04) != 0;  // EVEX.U: AVX512-FP16 forms
    int mm = p0 & 3;
    int map = mm == 1 ? 0x0F : mm == 2 ? 0x38 : mm == 3 ? 0x3A : 0;
    if (!map) throw UnsupportedOpcode(0x62, start, "EVEX mm");
    EvexCtx c;
    c.w = (p1 >> 7) & 1;
    int vvvv = (~(p1 >> 3)) & 0xF;
    c.pp = p1 & 3;
    c.prefix = c.pp == 0 ? 0 : c.pp == 1 ? 0x66 : c.pp == 2 ? 0xF3 : 0xF2;
    c.zeroing = (p2 & 0x80) != 0;
    c.ll = (p2 >> 5) & 3;
    c.broadcast = (p2 & 0x10) != 0;
    int v_ext = (p2 & 0x08) ? 0 : 1;
    c.src1 = vvvv | (v_ext << 4);
    c.mask = p2 & 7;
    c.start = start;
    c.u = u_bit;
    c.map = map;
    c.op = fetch1();
    int op = c.op;
    c.width = c.ll < 3 ? (128 << c.ll) : 512;
    if (c.ll == 3 && !c.broadcast)
        throw UnsupportedOpcode(op, start, "EVEX LL=3");
    // disp8 scaling (Python _evex_disp_scale)
    int scale;
    {
        int width = c.ll < 3 ? (128 << c.ll) : 512;
        bool fp16_3a = map == 0x3A && (c.pp == 0 || c.pp == 2) &&
                       (op == 0x08 || op == 0x0A || op == 0x26 ||
                        op == 0x27 || op == 0x52 || op == 0x53 ||
                        op == 0x56 || op == 0x57 || op == 0x66 ||
                        op == 0x67 || op == 0xC2);
        if (c.broadcast) {
            // FP16 broadcast is a 16-bit element, except the
            // complex forms (32-bit pair); GFNI affine (W=1)
            // broadcasts the 64-bit matrix.
            if (c.u && map == 0x38 && (c.pp == 2 || c.pp == 3) &&
                (op == 0x56 || op == 0x57 || op == 0xD6 || op == 0xD7))
                scale = 4;
            else if (c.u || fp16_3a)
                scale = 2;
            else
                scale = c.w ? 8 : 4;
        }
        else if (map == 0x3A && c.pp == 0 &&
                 (op == 0x0A || op == 0x27 || op == 0x53 ||
                  op == 0x57 || op == 0x67))
            scale = 2;  // scalar sh (map 3A, U=0)
        else if (map == 0x3A && op == 0xC2 && c.pp == 2)
            scale = 2;  // vcmpsh
        else if (c.u) {
            // AVX512-FP16 memory operand sizes (disp8 scaling)
            if (map == 0x0F && c.pp == 2 &&
                (op == 0x10 || op == 0x11 || op == 0x2C || op == 0x2D ||
                 op == 0x51 || op == 0x58 || op == 0x59 || op == 0x5A ||
                 op == 0x5C || op == 0x5D || op == 0x5E || op == 0x5F ||
                 op == 0xC2))
                scale = 2;              // scalar sh forms
            else if (map == 0x0F &&
                     (op == 0x2E || op == 0x2F || op == 0x6E || op == 0x7E))
                scale = 2;              // vcomish / vmovw m16
            else if (map == 0x0F && op == 0x1D && c.pp == 0)
                scale = 4;              // vcvtss2sh m32
            else if (map == 0x0F && op == 0x5A && c.pp == 3)
                scale = 8;              // vcvtsd2sh m64
            else if (map == 0x0F && (op == 0x2A || op == 0x7B) &&
                     c.pp == 2)
                scale = c.w ? 8 : 4;    // vcvtsi2sh / vcvtusi2sh
            else if (map == 0x0F && (op == 0x78 || op == 0x79) &&
                     c.pp == 2)
                scale = 2;              // vcvt(t)sh2usi
            else if (map == 0x38 && op == 0x13 && c.pp == 0)
                scale = 2;              // vcvtsh2ss
            else if (map == 0x38 &&
                     (op == 0x4D || op == 0x4F || op == 0x43 || op == 0x2D))
                scale = 2;              // scalar rcp/rsqrt/getexp/scalef
            else if (map == 0x38 && (op == 0x57 || op == 0xD7) &&
                     (c.pp == 2 || c.pp == 3))
                scale = 4;              // scalar complex pair
            else if (map == 0x3A && (op == 0x0A || op == 0x67))
                scale = 2;              // vrndscalesh / vfpclasssh
            else if (map == 0x38 && op == 0x13)
                scale = width / 16;     // vcvtph2psx half input
            else if (map == 0x0F && op == 0x5A && c.pp == 0)
                scale = width / 32;     // vcvtph2pd quarter input
            else if (map == 0x0F && (op == 0x78 || op == 0x79) &&
                     c.pp == 1)
                scale = width / 32;     // vcvt(t)ph2uqq quarter
            else if (map == 0x0F &&
                     (op == 0x5B || op == 0x78 || op == 0x79) &&
                     c.pp <= 2 && !(op == 0x5B && c.pp == 0))
                scale = width / 16;     // vcvt(t)ph2dq/udq
            else if (map == 0x0F && (op == 0x7A || op == 0x7B) &&
                     c.pp == 1)
                scale = width / 32;     // vcvt(t)ph2qq quarter
            else
                scale = width / 8;
        }
        else if (map == 0x38 && ((op >= 0x90 && op <= 0x93) ||
                                 (op >= 0xA0 && op <= 0xA3)))
            scale = c.w ? 8 : 4;  // gather/scatter element
        else if (map == 0x38 && (op == 0x62 || op == 0x63))
            scale = c.w ? 2 : 1;  // expand/compress b/w
        else if (map == 0x38 && op >= 0x88 && op <= 0x8B)
            scale = c.w ? 8 : 4;  // expand/compress d/q
        else if (map == 0x38 && (op == 0x18 || op == 0x58 || op == 0x78))
            scale = 4;
        else if (map == 0x38 && (op == 0x19 || op == 0x59)) scale = 8;
        else if (map == 0x38 && op == 0x79) scale = 2;
        else if (map == 0x38 && (op == 0x1A || op == 0x5A)) scale = 16;
        else if (map == 0x38 && (op == 0x1B || op == 0x5B)) scale = 32;
        else if (map == 0x38 && c.pp == 1 &&
                 (op == 0x2D || op == 0x43 || op == 0x4D || op == 0x4F))
            scale = c.w ? 8 : 4;  // scalar scalef/getexp/rcp14/rsqrt14
        else if (map == 0x3A && c.pp == 1 &&
                 (op == 0x51 || op == 0x53 || op == 0x55 ||
                  op == 0x57 || op == 0x67))
            scale = c.w ? 8 : 4;  // scalar range/minmax/fixup/...
        else if (map == 0x0F && (c.pp == 2 || c.pp == 3) &&
                 (op == 0x10 || op == 0x11 || op == 0x2A || op == 0x2C ||
                  op == 0x2D || op == 0x2E || op == 0x2F || op == 0x51 ||
                  op == 0x58 || op == 0x59 || op == 0x5A || op == 0x5C ||
                  op == 0x5D || op == 0x5E || op == 0x5F || op == 0xC2))
            scale = c.pp == 2 ? 8 : 4;
        else if (map == 0x0F && (op == 0x6E || op == 0x7E || op == 0xD6))
            scale = c.w ? 8 : 4;
        else if (map == 0x3A &&
                 (op == 0x18 || op == 0x19 || op == 0x38 || op == 0x39))
            scale = 16;
        else if (map == 0x3A &&
                 (op == 0x1A || op == 0x1B || op == 0x3A || op == 0x3B))
            scale = 32;  // insert/extract x8 (ymm operand)
        else if (map == 0x0F && op == 0x5A && c.pp == 0) scale = width / 16;
        else if (map == 0x0F &&
                 ((op == 0xE6 && c.pp == 2 && !c.w) ||
                  (op == 0x7A && c.pp == 2 && !c.w) ||
                  ((op == 0x78 || op == 0x79 || op == 0x7A ||
                    op == 0x7B) && c.pp == 1 && !c.w)))
            scale = width / 16;  // dq2pd/udq2pd/(t)ps2(u)qq
        else if (map == 0x38 && op >= 0x10 && op <= 0x35 &&
                 (op & 0x0F) <= 5) {
            // pmovsx/zx (66, op>=0x20): memory holds the narrow
            // source; pmov down-convert (F3): narrow result.  Note
            // this also covers vcvtph2ps (0x13, pp=66) at width/8,
            // exactly as Python's table orders it.
            static const int down[6][2] = {{16, 8}, {32, 8}, {64, 8},
                                           {32, 16}, {64, 16}, {64, 32}};
            static const int up[6][2] = {{8, 16}, {8, 32}, {8, 64},
                                         {16, 32}, {16, 64}, {32, 64}};
            if (c.pp == 2)
                scale = (width / down[op & 0x0F][0]) *
                        (down[op & 0x0F][1] / 8);
            else if (op >= 0x20)
                scale = (width / up[op & 0x0F][1]) * (up[op & 0x0F][0] / 8);
            else
                scale = width / 8;
        }
        else if (map == 0x38 && op == 0x13) scale = width / 16;
        else if (map == 0x3A && op == 0x1D) scale = width / 16;
        else scale = width / 8;
    }
    if (map == 0x38 && ((op >= 0x90 && op <= 0x93) ||
                        (op >= 0xA0 && op <= 0xA3))) {
        // VSIB gather/scatter decode (Python _decode_vsib with index_ext=V'<<4)
        int modrm = fetch1();
        int mod = modrm >> 6, regf = (modrm >> 3) & 7, rm = modrm & 7;
        c.ridx = (regf | ((r_ext >> 3 & 1) << 3)) | (r_ext & 16);
        if (mod == 3) throw UnsupportedOpcode(modrm, rip, "VSIB mod=3");
        if (rm != 4) throw UnsupportedOpcode(modrm, rip, "VSIB without SIB");
        int sib = fetch1();
        c.vsib_scale = 1 << (sib >> 6);
        c.vsib_index = ((sib >> 3) & 7) | x_ext | (v_ext << 4);
        int base_reg = (sib & 7) | b_ext;
        uint64_t base;
        if (mod == 0 && (sib & 7) == 5) {
            int64_t disp = (int64_t)fetch_int(4, true);
            base = rip + (uint64_t)disp;
        } else {
            base = reg[base_reg & 15];
            if (mod == 1) base += (uint64_t)((int64_t)fetch_int(1, true) * scale);
            else if (mod == 2) base += fetch_int(4, true);
        }
        if (addr32) base &= 0xFFFFFFFFull;
        c.vsib = true;
        c.vsib_base = base + seg_base;
        c.is_reg = false;
        c.rmv = c.vsib_base;
    } else {
        int imm_len = (map == 0x3A ||
                       (map == 0x0F &&
                        (op == 0x70 || op == 0x71 || op == 0x72 ||
                         op == 0x73 || op == 0xC2 || op == 0xC4 ||
                         op == 0xC5 || op == 0xC6)))
                          ? 1
                          : 0;
        int modrm = fetch1();
        int mod = modrm >> 6, regf = (modrm >> 3) & 7, rm = modrm & 7;
        c.ridx = regf | r_ext;
        if (mod == 3) {
            c.is_reg = true;
            c.rmv = rm | b_ext | (x_ext << 1);  // bit4 from EVEX.X
        } else {
            uint64_t addr;
            if (rm == 4) {  // SIB
                int sib = fetch1();
                int sib_scale = 1 << (sib >> 6);
                int index = ((sib >> 3) & 7) | (x_ext >> 1);
                int base = (sib & 7) | b_ext;
                if (mod == 0 && (sib & 7) == 5) {
                    addr = fetch_int(4, true);  // disp32 absolute
                } else {
                    addr = reg[base & 15];
                    if (mod == 1)
                        addr += (uint64_t)((int64_t)fetch_int(1, true) * scale);
                    else if (mod == 2)
                        addr += fetch_int(4, true);
                }
                if (((sib >> 3) & 7) != 4 || x_ext)
                    addr += reg[index & 15] * sib_scale;
            } else if (mod == 0 && rm == 5) {  // RIP-relative
                int64_t disp = (int64_t)fetch_int(4, true);
                addr = rip + imm_len + (uint64_t)disp;
            } else {
                addr = reg[(rm | b_ext) & 15];
                if (mod == 1)
                    addr += (uint64_t)((int64_t)fetch_int(1, true) * scale);
                else if (mod == 2)
                    addr += fetch_int(4, true);
            }
            if (addr32) addr &= 0xFFFFFFFFull;
            c.is_reg = false;
            c.rmv = addr + seg_base;
        }
    }
    if (c.broadcast && c.is_reg) {
        // Embedded rounding {rn/rd/ru/rz-sae}: LL is the rounding
        // mode, packed forms are 512-bit, scalar forms stay
        // 128-bit.  Directed modes (LL != 0) exist only on forms
        // with rounding control (Python _evex_er_allowed,
        // assembler-verified); elsewhere the encoding is #UD on
        // hardware, reported as UnsupportedOpcode.  LL == 0 is
        // {rn-sae} on those forms and plain {sae} on the
        // sae-only forms (trunc converts, min/max, getexp, comi,
        // exact widening converts); the encoding is identical,
        // so the LL == 0 whitelist is ER-allowed union sae-only,
        // enforced the same way -- {sae} anywhere else is #UD.
        if (c.ll != 0 && !evex_er_allowed(map, op, c.pp, c.w, c.u))
            throw UnsupportedOpcode(
                op, start,
                "EVEX directed embedded rounding on form without "
                "rounding control");
        if (c.ll == 0 && !evex_sae_allowed(map, op, c.pp, c.w, c.u))
            throw UnsupportedOpcode(
                op, start,
                "EVEX {sae} on form without rounding/sae control");
        c.er = c.ll;
        c.width = evex_is_scalar_form(map, op, c.pp, c.u) ? 128 : 512;
        c.broadcast = false;
    }
    if (!evex_exec(c)) {
        char buf[96];
        std::snprintf(buf, sizeof(buf),
                      "EVEX map %02x op %02x pp %d W %d LL %d (outside "
                      "implemented AVX-512 subset)",
                      map, op, c.pp, c.w, c.ll);
        throw UnsupportedOpcode(op, start, buf);
    }
}

bool X86::evex_exec(EvexCtx& c) {
    if (c.u || (c.map == 0x3A && !c.w && (c.pp == 0 || c.pp == 2) &&
                (c.op == 0x08 || c.op == 0x0A || c.op == 0x26 ||
                 c.op == 0x27 || c.op == 0x52 || c.op == 0x53 ||
                 c.op == 0x56 || c.op == 0x57 || c.op == 0x66 ||
                 c.op == 0x67 || c.op == 0xC2)))
        // map-3A FP16 forms encode with U=0 and pp=0/2
        return evex_fp16(c);
    if (c.map == 0x38 && c.op >= 0x90 && c.op <= 0x93)
        return evex_gather(c);
    if (c.map == 0x38 && c.op >= 0xA0 && c.op <= 0xA3)
        return evex_scatter(c);
    if (c.map == 0x0F) return evex_0f(c);
    if (c.map == 0x38) return evex_38(c);
    return evex_3a(c);
}

bool X86::evex_gather(EvexCtx& c) {
    if (c.prefix != 0x66 || !c.vsib) return false;
    int width = c.width, op = c.op;
    int index_bits = (op == 0x91 || op == 0x93) ? 64 : 32;
    int elem_bits = c.w ? 64 : 32;
    int count = width / std::max(index_bits, elem_bits);
    Vec512 idxv = and512(zmm[c.vsib_index], mask512(width));
    Vec512 outv = evex_dest_old(c);
    for (int i = 0; i < count; ++i) {
        if (c.mask && !((k[c.mask] >> i) & 1)) {
            if (c.zeroing) sl(outv, i, elem_bits, 0);
            continue;  // fault suppression for masked-off lanes
        }
        int64_t idx = gls(idxv, i, index_bits);
        uint64_t addr = c.vsib_base + (uint64_t)(idx * c.vsib_scale);
        sl(outv, i, elem_bits, read_int(addr, elem_bits / 8));
    }
    int saved = c.mask;
    c.mask = 0;
    evex_set_dest(c, outv, elem_bits);
    c.mask = saved;
    return true;
}

bool X86::evex_scatter(EvexCtx& c) {
    // 66 0F38 A0 vpscatterdd/dq, A1 vpscatterqd/qq, A2 vscatterdps/dpd,
    // A3 vscatterqps/qpd.  ModRM reg is the source vector, VSIB gives
    // addresses, writemask selects elements (masked-off lanes are
    // fault-suppressed).  Duplicate addresses: lane order, last wins
    // (Python _evex_scatter).
    if (c.prefix != 0x66 || !c.vsib) return false;
    int width = c.width, op = c.op;
    int index_bits = (op == 0xA1 || op == 0xA3) ? 64 : 32;
    int elem_bits = c.w ? 64 : 32;
    int count = width / std::max(index_bits, elem_bits);
    Vec512 idxv = and512(zmm[c.vsib_index], mask512(width));
    Vec512 vals = and512(zmm[c.ridx], mask512(width));
    for (int i = 0; i < count; ++i) {
        if (c.mask && !((k[c.mask] >> i) & 1)) continue;
        uint64_t addr = c.vsib_base +
                        (uint64_t)(gls(idxv, i, index_bits) *
                                   (int64_t)c.vsib_scale);
        write_int(addr, gl(vals, i, elem_bits), elem_bits / 8);
    }
    return true;
}

// AVX512-FP16 (EVEX.U=1, plus the U=0 map-3A imm8 forms); mirror
// of Python _evex_fp16.  False = outside the implemented subset
// (invalid pp/W/LL combinations, complex dest==src), reported as
// UnsupportedOpcode by the caller.
bool X86::evex_fp16(EvexCtx& c) {
    int pp = c.pp, width = c.width, op = c.op, map = c.map;
    bool w = c.w != 0;
    bool scalar = evex_is_scalar_form(map, op, pp, c.u);
    int er = c.er < 0 ? 0 : c.er;
    if (scalar && c.ll != 0 && c.er < 0 && width != 128)
        return false;  // LL must be 0 for scalar forms
    auto src2_lanes = [&](int src_width = -1) {
        int sw = src_width < 0 ? width : src_width;
        Vec512 v = evex_src2(c, sw);
        std::vector<uint16_t> out;
        for (int i = 0; i < sw / 16; ++i)
            out.push_back((uint16_t)gl(v, i, 16));
        return out;
    };
    auto src1_lanes = [&]() {
        Vec512 v = evex_src1(c);
        std::vector<uint16_t> out;
        for (int i = 0; i < width / 16; ++i)
            out.push_back((uint16_t)gl(v, i, 16));
        return out;
    };
    auto set_packed = [&](const std::vector<uint64_t>& vals, int lane,
                          int dest_width = -1) {
        int dw = dest_width < 0 ? width : dest_width;
        Vec512 r;
        for (int i = 0; i < dw / lane && i < (int)vals.size(); ++i)
            sl(r, i, lane, vals[i]);
        evex_set_dest(c, r, lane, dw);
    };
    auto set_packed16 = [&](const std::vector<uint16_t>& vals,
                            int dest_width = -1) {
        std::vector<uint64_t> v(vals.begin(), vals.end());
        set_packed(v, 16, dest_width);
    };

    // ---------------- map 0F ----------------
    if (map == 0x0F) {
        if ((op == 0x51 || op == 0x58 || op == 0x59 || op == 0x5C ||
             op == 0x5D || op == 0x5E || op == 0x5F) &&
            (pp == 0 || pp == 2) && !w) {
            int arith = op == 0x58 ? 0 : op == 0x59 ? 2 : op == 0x5C ? 1
                        : op == 0x5D ? 4 : op == 0x5E ? 3 : 5;
            if (pp == 2) {             // scalar sh
                uint16_t b = src2_lanes(128)[0];
                uint16_t r;
                if (op == 0x51) r = h_unary(0, b, er);
                else {
                    uint16_t a = (uint16_t)gl(evex_src1(c, 128), 0, 16);
                    r = h_arith(arith, a, b, er);
                }
                evex_scalar_dest16(c, r);
            } else {                   // packed ph
                auto bv = src2_lanes();
                std::vector<uint16_t> out;
                if (op == 0x51) {
                    for (uint16_t y : bv) out.push_back(h_unary(0, y, er));
                } else {
                    auto av = src1_lanes();
                    for (size_t i = 0; i < bv.size(); ++i)
                        out.push_back(h_arith(arith, av[i], bv[i], er));
                }
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x10 || op == 0x11) && pp == 2 && !w) {
            if (op == 0x10) {          // vmovsh load / merge
                if (c.is_reg) {
                    evex_scalar_dest16(c, gl(zmm[c.rmv], 0, 16));
                } else {
                    uint64_t low = read_int(c.rmv, 2);
                    Vec512 base = c.mask ? evex_dest_old(c, 128)
                                         : Vec512{};
                    evex_scalar_dest16(c, low, &base);
                }
            } else {                   // vmovsh store
                uint64_t low = gl(zmm[c.ridx], 0, 16);
                if (c.is_reg) {
                    Vec512 base = evex_src1(c, 128);
                    if (c.mask && !(k[c.mask] & 1))
                        low = c.zeroing ? 0 : gl(base, 0, 16);
                    sl(base, 0, 16, low);
                    zmm[c.rmv] = and512(base, mask512(128));
                } else if (!c.mask || (k[c.mask] & 1)) {
                    write_int(c.rmv, low, 2);
                }
            }
            return true;
        }
        if (op == 0x6E && pp == 2 && !w && c.is_reg) {
            // vmovw xmm, xmm (pp=F3 distinguishes from GPR form)
            uint64_t low = gl(zmm[c.rmv], 0, 16);
            Vec512 base = (c.mask && !c.zeroing)
                              ? evex_dest_old(c, 128) : Vec512{};
            evex_scalar_dest16(c, low, &base);
            return true;
        }
        if ((op == 0x6E || op == 0x7E) && pp == 1 && !w) {
            if (op == 0x6E) {          // vmovw xmm, r32/m16
                uint64_t low = c.is_reg
                                   ? get_reg((int)c.rmv, 4, true) & 0xFFFF
                                   : read_int(c.rmv, 2);
                Vec512 base = (c.mask && !c.zeroing)
                                  ? evex_dest_old(c, 128) : Vec512{};
                evex_scalar_dest16(c, low, &base);
            } else {                   // vmovw r/m16, xmm
                uint64_t low = gl(zmm[c.ridx], 0, 16);
                if (c.is_reg) set_reg((int)c.rmv, low, 4, true);
                else if (!c.mask || (k[c.mask] & 1))
                    write_int(c.rmv, low, 2);
            }
            return true;
        }
        if ((op == 0x2E || op == 0x2F) && pp == 0 && !w) {
            double a = h_to_double((uint16_t)gl(zmm[c.ridx], 0, 16));
            double b = h_to_double(src2_lanes(128)[0]);
            of = sf = af = false;
            if (std::isnan(a) || std::isnan(b)) {
                zf = pf = cf = true;
            } else if (a > b) {
                zf = pf = cf = false;
            } else if (a < b) {
                zf = pf = false;
                cf = true;
            } else {
                zf = true;
                pf = cf = false;
            }
            return true;
        }
        if (op == 0x2A && pp == 2) {   // vcvtsi2sh
            int size = w ? 8 : 4;
            uint64_t src = c.is_reg ? get_reg((int)c.rmv, size, true)
                                    : read_int(c.rmv, size);
            evex_scalar_dest16(c, h_from_i64(sext(src, size * 8)));
            return true;
        }
        if (op == 0x7B && pp == 2) {   // vcvtusi2sh
            int size = w ? 8 : 4;
            uint64_t src = c.is_reg ? get_reg((int)c.rmv, size, true)
                                    : read_int(c.rmv, size);
            evex_scalar_dest16(c, h_from_u64(src));
            return true;
        }
        if ((op == 0x2C || op == 0x2D) && pp == 2 && !c.broadcast) {
            // vcvttsh2si / vcvtsh2si
            double val = h_to_double(src2_lanes(128)[0]);
            int size = w ? 8 : 4;
            int64_t lo = size == 8 ? INT64_MIN : -(1ll << 31);
            int64_t result;
            if (std::isnan(val) || std::isinf(val)) {
                result = lo;
            } else if (op == 0x2D &&
                       !round_int_mode_range(
                           val, er, lo,
                           size == 8 ? INT64_MAX : 2147483647ll,
                           result)) {
                result = lo;
            } else if (op == 0x2C) {
                double r = std::trunc(val);
                result = (r < (double)lo ||
                          r > (size == 8 ? 9223372036854775807.0
                                          : 2147483647.0))
                             ? lo : (int64_t)r;
            }
            set_reg(c.ridx, (uint64_t)result, size, true);
            return true;
        }
        if ((op == 0x78 || op == 0x79) && pp == 2) {
            // vcvttsh2usi / vcvtsh2usi; indefinite = 0x8000...
            double val = h_to_double(src2_lanes(128)[0]);
            int size = w ? 8 : 4;
            uint64_t result;
            int64_t signed_r = 0;
            if (std::isnan(val) || std::isinf(val) ||
                (er == 0 && val < -0.5)) {
                result = 1ull << (size * 8 - 1);
            } else if (op == 0x79 && size == 4 &&
                       round_int_mode_range(val, er, 0, 4294967295ll,
                                            signed_r)) {
                result = (uint64_t)signed_r;
            } else if (op == 0x79 && size == 4) {
                result = 1ull << 31;
            } else {
                double r = op == 0x78 ? std::trunc(val)
                           : er == 1  ? std::floor(val)
                           : er == 2  ? std::ceil(val)
                           : er == 3  ? std::trunc(val)
                                      : std::nearbyint(val);
                if (r < 0) r = (op == 0x78 || er == 0) ? 0 : -1;
                result = r < 0 ||
                                 r > (size == 8
                                          ? 18446744073709551615.0
                                          : 4294967295.0)
                             ? (1ull << (size * 8 - 1)) : (uint64_t)r;
            }
            set_reg(c.ridx, result, size, true);
            return true;
        }
        if (op == 0x1D && pp == 0 && !w) {
            // vcvtss2sh scalar
            uint32_t raw = (uint32_t)gl(evex_src2(c, 128), 0, 32);
            evex_scalar_dest16(c, h_from_f32_bits(raw, er));
            return true;
        }
        if (op == 0x1D && pp == 1 && !w) {
            // vcvtps2phx: LL = source width, dest half as wide
            Vec512 src = evex_src2(c);
            std::vector<uint16_t> out;
            for (int i = 0; i < width / 32; ++i)
                out.push_back(h_from_f32_bits((uint32_t)gl(src, i, 32), er));
            set_packed16(out, width / 2);
            return true;
        }
        if (op == 0x5A) {
            if (pp == 0 && !w) {       // vcvtph2pd
                auto halves = src2_lanes(width / 4);
                std::vector<double> vals;
                for (uint16_t h : halves) vals.push_back(h_to_double(h));
                evex_set_dest(c, fp_pack512(vals, width, true), 64);
                return true;
            }
            if (pp == 1 && w) {        // vcvtpd2ph
                Vec512 src = evex_src2(c);
                std::vector<uint16_t> out;
                for (int i = 0; i < width / 64; ++i)
                    out.push_back(h_from_f64_bits(gl(src, i, 64), er));
                set_packed16(out, width / 4);
                return true;
            }
            if (pp == 2 && !w) {       // vcvtsh2sd
                double val = h_to_double(src2_lanes(128)[0]);
                Vec512 base = evex_src1(c, 128);
                uint64_t low;
                if (c.mask && !(k[c.mask] & 1))
                    low = c.zeroing ? 0 : gl(base, 0, 64);
                else
                    low = bits_of(val);
                sl(base, 0, 64, low);
                zmm[c.ridx] = and512(base, mask512(128));
                return true;
            }
            if (pp == 3 && w) {        // vcvtsd2sh
                uint64_t raw = gl(evex_src2(c, 128), 0, 64);
                evex_scalar_dest16(c, h_from_f64_bits(raw, er));
                return true;
            }
            return false;
        }
        // packed int<->ph converts (encodings clang-verified)
        int conv_dir = 0, conv_lane = 0;  // dir: 1 to_ph, 2 to_int
        bool conv_signed = false;
        if (op == 0x5B && pp == 0) {
            conv_dir = 1; conv_lane = w ? 64 : 32; conv_signed = true;
        } else if (op == 0x5B && (pp == 1 || pp == 2) && !w) {
            conv_dir = 2; conv_lane = 32; conv_signed = true;
        } else if (op == 0x7A && pp == 3) {
            conv_dir = 1; conv_lane = w ? 64 : 32; conv_signed = false;
        } else if (op == 0x7A && pp == 1 && !w) {
            conv_dir = 2; conv_lane = 64; conv_signed = true;
        } else if (op == 0x7B && pp == 1 && !w) {
            conv_dir = 2; conv_lane = 64; conv_signed = true;
        } else if ((op == 0x78 || op == 0x79) && (pp == 0 || pp == 1) &&
                   !w) {
            conv_dir = 2; conv_lane = pp == 0 ? 32 : 64;
            conv_signed = false;
        } else if ((op == 0x7C || op == 0x7D) && (pp == 0 || pp == 1) &&
                   !w) {
            conv_dir = 2; conv_lane = 16; conv_signed = pp == 1;
        } else if (op == 0x7D && (pp == 2 || pp == 3) && !w) {
            conv_dir = 1; conv_lane = 16; conv_signed = pp == 2;
        }
        if (conv_dir && !c.broadcast) {
            bool trunc = op == 0x78 || op == 0x7C ||
                         (op == 0x5B && pp == 2) ||
                         (op == 0x7A && pp == 1);
            if (conv_dir == 1) {
                Vec512 src = evex_src2(c);
                std::vector<uint16_t> out;
                for (int i = 0; i < width / conv_lane; ++i) {
                    uint64_t v = gl(src, i, conv_lane);
                    out.push_back(conv_signed
                                      ? h_from_i64(sext(v, conv_lane),
                                                   er)
                                      : h_from_u64(v, er));
                }
                set_packed16(out, width * 16 / conv_lane);
            } else {
                auto halves = src2_lanes(width * 16 / conv_lane);
                std::vector<uint64_t> out;
                for (uint16_t h : halves) {
                    double val = h_to_double(h);
                    if (conv_signed) {
                        int64_t lo = -(1ll << (conv_lane - 1));
                        if (std::isnan(val) || std::isinf(val)) {
                            out.push_back((uint64_t)lo &
                                          mask_bits(conv_lane));
                            continue;
                        }
                        int64_t ri;
                        if (trunc) {
                            double r = std::trunc(val);
                            ri = (int64_t)r;
                            if (ri < lo || ri > -lo - 1) ri = lo;
                        } else if (!round_int_mode_range(
                                       val, er, lo, -lo - 1, ri)) {
                            ri = lo;
                        }
                        out.push_back((uint64_t)ri &
                                      mask_bits(conv_lane));
                    } else {
                        if (std::isnan(val) || std::isinf(val) ||
                            (er == 0 && val < -0.5)) {
                            out.push_back(1ull << (conv_lane - 1));
                            continue;
                        }
                        int64_t ri;
                        if (!trunc && conv_lane <= 32 &&
                            round_int_mode_range(
                                val, er, 0,
                                (int64_t)mask_bits(conv_lane), ri)) {
                            out.push_back((uint64_t)ri);
                            continue;
                        }
                        double r = trunc ? std::trunc(val)
                                   : er == 1 ? std::floor(val)
                                   : er == 2 ? std::ceil(val)
                                   : er == 3 ? std::trunc(val)
                                             : std::nearbyint(val);
                        if (r < 0) r = (trunc || er == 0) ? 0 : -1;
                        out.push_back(r >= 0 &&
                                              r <= (double)mask_bits(
                                                       conv_lane)
                                          ? (uint64_t)r
                                          : (1ull << (conv_lane - 1)));
                    }
                }
                set_packed(out, conv_lane);
            }
            return true;
        }
        return false;
    }
    // ---------------- map 38 ----------------
    if (map == 0x38) {
        if ((pp == 2 || pp == 3) &&
            (op == 0x56 || op == 0x57 || op == 0xD6 || op == 0xD7) &&
            !w) {
            // complex multiply-add/multiply: pp=F3 normal, pp=F2
            // conjugate-of-src2; 56/57 accumulate into dest,
            // D6/D7 multiply only; 57/D7 scalar low pair.
            // Masking/broadcast per 32-bit pair.  Dest aliasing a
            // source register is architecturally #UD; report
            // unsupported instead of executing it.
            if (c.ridx == c.src1 || (c.is_reg && c.ridx == (int)c.rmv))
                return false;
            bool conjugate = pp == 3;
            bool accumulate = op == 0x56 || op == 0x57;
            Vec512 destv = evex_dest_old(c);
            auto s1 = src1_lanes();
            auto s2 = src2_lanes();
            std::vector<uint64_t> pairs;
            for (size_t i = 0; i + 1 < s1.size(); i += 2) {
                uint16_t re, im;
                h_complex_pair(s1[i], s1[i + 1], s2[i], s2[i + 1],
                               (uint16_t)gl(destv, (int)i, 16),
                               (uint16_t)gl(destv, (int)i + 1, 16),
                               conjugate, accumulate, re, im, er);
                pairs.push_back(re | ((uint32_t)im << 16));
            }
            if (op == 0x57 || op == 0xD7)
                evex_scalar_dest32(c, pairs[0]);
            else
                set_packed(pairs, 32);
            return true;
        }
        if (pp == 1 && op >= 0x96 && op <= 0xBF && (op & 0x0F) >= 0x6 &&
            !w) {
            // FMA ph/sh, same form/kind layout as ps/pd
            int form = (op >> 4) & 3, kind = op & 0x0F;
            bool scalar_fma = kind == 0x9 || kind == 0xB ||
                              kind == 0xD || kind == 0xF;
            Vec512 destv = evex_dest_old(c);
            auto s1 = src1_lanes();
            auto s2 = src2_lanes();
            std::vector<uint16_t> out;
            for (size_t i = 0; i < s1.size(); ++i) {
                uint16_t d = (uint16_t)gl(destv, (int)i, 16);
                uint16_t x1 = s1[i], x2 = s2[i], a, b, cc;
                if (form == 1) { a = d; b = x2; cc = x1; }
                else if (form == 2) { a = x1; b = d; cc = x2; }
                else { a = x1; b = x2; cc = d; }
                bool neg, sub;
                if (kind == 0x8 || kind == 0x9) { neg = sub = false; }
                else if (kind == 0xA || kind == 0xB) {
                    neg = false; sub = true;
                } else if (kind == 0xC || kind == 0xD) {
                    neg = true; sub = false;
                } else if (kind == 0xE || kind == 0xF) {
                    neg = sub = true;
                } else if (kind == 0x6) {
                    neg = false; sub = (i % 2 == 0);
                } else if (kind == 0x7) {
                    neg = false; sub = (i % 2 == 1);
                } else {
                    return false;
                }
                out.push_back(h_fma(a, b, cc, neg, sub, er));
            }
            if (scalar_fma) evex_scalar_dest16(c, out[0]);
            else set_packed16(out);
            return true;
        }
        if (op == 0x13 && pp == 1 && !w) {
            // vcvtph2psx: LL = dest width, source half as wide
            auto halves = src2_lanes(width / 2);
            std::vector<double> vals;
            for (uint16_t h : halves) vals.push_back(h_to_double(h));
            evex_set_dest(c, fp_pack512(vals, width, false), 32);
            return true;
        }
        if (op == 0x13 && pp == 0 && !w) {
            // vcvtsh2ss scalar
            double val = h_to_double(src2_lanes(128)[0]);
            Vec512 base = evex_src1(c, 128);
            uint64_t low;
            if (c.mask && !(k[c.mask] & 1))
                low = c.zeroing ? 0 : gl(base, 0, 32);
            else
                low = bits_of((float)val);
            sl(base, 0, 32, low);
            zmm[c.ridx] = and512(base, mask512(128));
            return true;
        }
        if ((op == 0x4C || op == 0x4E || op == 0x4D || op == 0x4F) &&
            pp == 1 && !w) {
            int unary = (op == 0x4C || op == 0x4D) ? 1 : 2;  // rcp/rsqrt
            if (op == 0x4D || op == 0x4F)
                evex_scalar_dest16(c, h_unary(unary, src2_lanes(128)[0]));
            else {
                std::vector<uint16_t> out;
                for (uint16_t y : src2_lanes())
                    out.push_back(h_unary(unary, y));
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x42 || op == 0x43) && pp == 1 && !w) {
            if (op == 0x43)            // vgetexpsh
                evex_scalar_dest16(c, h_unary(3, src2_lanes(128)[0]));
            else {
                std::vector<uint16_t> out;
                for (uint16_t y : src2_lanes())
                    out.push_back(h_unary(3, y));
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x2C || op == 0x2D) && pp == 1 && !w) {
            // vscalefph / vscalefsh: a * 2^floor(b), exact
            if (op == 0x2D) {
                uint16_t a = (uint16_t)gl(evex_src1(c, 128), 0, 16);
                evex_scalar_dest16(c, h_scalef(a, src2_lanes(128)[0], er));
            } else {
                auto av = src1_lanes();
                auto bv = src2_lanes();
                std::vector<uint16_t> out;
                for (size_t i = 0; i < bv.size(); ++i)
                    out.push_back(h_scalef(av[i], bv[i], er));
                set_packed16(out);
            }
            return true;
        }
        return false;
    }
    // ---------------- map 3A ----------------
    if (map == 0x3A) {
        if ((op == 0x52 || op == 0x53) && pp == 0 && !w) {
            int imm = fetch1();        // vminmaxph / vminmaxsh
            if (imm & 0xE0) return false;  // imm8[7:5] reserved
            if (op == 0x53) {
                uint64_t a = gl(evex_src1(c, 128), 0, 16);
                uint64_t b = c.is_reg ? src2_lanes(128)[0]
                                      : read_int(c.rmv, 2);
                evex_scalar_dest16(
                    c, minmax_bits(a, b, 0x8000, 0x7C00, 0x0200, imm));
            } else {
                auto av = src1_lanes(), bv = src2_lanes();
                std::vector<uint16_t> out;
                for (size_t i = 0; i < av.size(); ++i)
                    out.push_back((uint16_t)minmax_bits(
                        av[i], bv[i], 0x8000, 0x7C00, 0x0200, imm));
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x26 || op == 0x27) && pp == 0 && !w) {
            int imm = fetch1();        // vgetmantph/sh
            if (imm & 0xF0) return false;  // imm8[7:4] must be 0
            if (op == 0x27) {
                evex_scalar_dest16(c, h_getmant(src2_lanes(128)[0], imm));
            } else {
                std::vector<uint16_t> out;
                for (uint16_t y : src2_lanes())
                    out.push_back(h_getmant(y, imm));
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x56 || op == 0x57) && pp == 0 && !w) {
            int imm = fetch1();        // vreduceph/sh
            if (op == 0x57) {
                evex_scalar_dest16(c, h_reduce(src2_lanes(128)[0], imm));
            } else {
                std::vector<uint16_t> out;
                for (uint16_t y : src2_lanes())
                    out.push_back(h_reduce(y, imm));
                set_packed16(out);
            }
            return true;
        }
        if (op == 0xC2 && (pp == 0 || pp == 2) && !w) {
            int imm = fetch1() & 31;   // vcmpph / vcmpsh -> k
            uint64_t bits = 0;
            if (pp == 2) {
                double a = h_to_double(
                    (uint16_t)gl(evex_src1(c, 128), 0, 16));
                double b = h_to_double(src2_lanes(128)[0]);
                bits = cmp_pred(imm, a, b) ? 1 : 0;
            } else {
                auto av = src1_lanes();
                auto bv = src2_lanes();
                for (size_t i = 0; i < bv.size(); ++i)
                    if (cmp_pred(imm, h_to_double(av[i]),
                                 h_to_double(bv[i])))
                        bits |= 1ull << i;
            }
            evex_set_dest_k(c, bits);
            return true;
        }
        if ((op == 0x08 || op == 0x0A) && pp == 0 && !w) {
            int imm = fetch1();        // vrndscaleph/sh
            int mode = imm & 3;
            if (imm & 4) mode = 0;     // MXCSR (RN here)
            int frac_bits = (imm >> 4) & 0xF;
            if (op == 0x0A) {
                evex_scalar_dest16(
                    c, h_rndscale(src2_lanes(128)[0], mode, frac_bits));
            } else {
                std::vector<uint16_t> out;
                for (uint16_t y : src2_lanes())
                    out.push_back(h_rndscale(y, mode, frac_bits));
                set_packed16(out);
            }
            return true;
        }
        if ((op == 0x66 || op == 0x67) && pp == 0 && !w) {
            int imm = fetch1();        // vfpclassph/sh -> k
            auto fpclass = [&](uint16_t h) {
                // imm8 class bits: 01 QNaN, 02 +0, 04 -0, 08 +inf,
                // 10 -inf, 20 subnormal, 40 negative finite,
                // 80 SNaN.  Positive finite normals match none.
                bool sign = (h & 0x8000) != 0;
                int exp = (h >> 10) & 0x1F, frac = h & 0x3FF;
                int cls = 0;
                if (exp == 0x1F && frac)
                    cls = (frac & 0x200) ? 0x01 : 0x80;
                else if (exp == 0x1F)
                    cls = sign ? 0x10 : 0x08;
                else if (exp == 0 && frac == 0)
                    cls = sign ? 0x04 : 0x02;
                else {
                    if (exp == 0) cls |= 0x20;
                    if (sign) cls |= 0x40;
                }
                return (imm & cls) ? 1 : 0;
            };
            uint64_t bits = 0;
            if (op == 0x67) {
                bits = fpclass(src2_lanes(128)[0]);
            } else {
                auto bv = src2_lanes();
                for (size_t i = 0; i < bv.size(); ++i)
                    bits |= (uint64_t)fpclass(bv[i]) << i;
            }
            evex_set_dest_k(c, bits);
            return true;
        }
        return false;
    }
    return false;
}

bool X86::evex_0f(EvexCtx& c) {
    int prefix = c.prefix, width = c.width, op = c.op;
    bool pd = c.w != 0;
    auto fp_lanes = [&](const Vec512& v, bool pd_) {
        return fp_unpack512(v, width, pd_);
    };
    if (op == 0x10 || op == 0x11 || op == 0x28 || op == 0x29 || op == 0x6F ||
        op == 0x7F || op == 0x2B || op == 0xE7) {
        bool scalar = (op == 0x10 || op == 0x11) &&
                      (prefix == 0xF2 || prefix == 0xF3);
        bool load = op == 0x10 || op == 0x28 || op == 0x6F;
        if (scalar) {
            bool spd = prefix == 0xF2;
            int size = spd ? 8 : 4;
            if (load) {
                uint64_t low = c.is_reg ? gl(zmm[c.rmv], 0, size * 8)
                                        : read_int(c.rmv, size);
                evex_scalar_dest(c, low, spd);
            } else {
                uint64_t low = gl(zmm[c.ridx], 0, size * 8);
                if (c.is_reg) {
                    Vec512 base = evex_src1(c, 128);
                    sl(base, 0, size * 8, low);
                    zmm[c.rmv] = and512(base, mask512(128));
                } else {
                    write_int(c.rmv, low, size);
                }
            }
            return true;
        }
        int lane = pd ? 64 : 32;
        if (load) {
            evex_set_dest(c, evex_src2(c), lane);
        } else {
            Vec512 val = and512(zmm[c.ridx], mask512(width));
            if (c.is_reg) {
                if (c.mask) {
                    Vec512 old = and512(zmm[c.rmv], mask512(width));
                    Vec512 out;
                    for (int i = 0; i < width / lane; ++i) {
                        if ((k[c.mask] >> i) & 1)
                            sl(out, i, lane, gl(val, i, lane));
                        else if (!c.zeroing)
                            sl(out, i, lane, gl(old, i, lane));
                    }
                    val = out;
                }
                zmm[c.rmv] = val;
            } else if (c.mask) {
                for (int i = 0; i < width / lane; ++i)
                    if ((k[c.mask] >> i) & 1)
                        write_int(c.rmv + i * (lane / 8), gl(val, i, lane),
                                  lane / 8);
            } else {
                write(c.rmv, reinterpret_cast<const uint8_t*>(val.w),
                      width / 8);
            }
        }
        return true;
    }
    if (op == 0x2A && (prefix == 0xF2 || prefix == 0xF3)) {
        bool spd = prefix == 0xF2;  // vcvtsi2ss/sd
        int size = c.w ? 8 : 4;
        uint64_t src = c.is_reg ? get_reg((int)c.rmv, size, true)
                                : read_int(c.rmv, size);
        double val = (double)sext(src, size * 8);
        evex_scalar_dest(c, spd ? bits_of(val) : bits_of((float)val), spd);
        return true;
    }
    if ((op == 0x2C || op == 0x2D) && (prefix == 0xF2 || prefix == 0xF3)) {
        bool spd = prefix == 0xF2;  // vcvtt/cvt ss/sd -> si
        double val = fp_unpack512(evex_src2(c, 128), 128, spd)[0];
        int size = c.w ? 8 : 4;
        int64_t result;
        int64_t lo = -(1ll << (size * 8 - 1));
        if (std::isnan(val) || std::isinf(val)) {
            result = lo;
        } else if (op == 0x2D &&
                   !round_int_mode_range(val, c.er < 0 ? 0 : c.er,
                                         lo, -lo - 1, result)) {
            result = lo;
        } else if (op == 0x2C) {
            double r = std::trunc(val);
            if (r < (double)lo || r > (double)(-lo - 1)) result = lo;
            else result = (int64_t)r;
        }
        set_reg(c.ridx, (uint64_t)result, size, true);
        return true;
    }
    if ((op == 0x2E || op == 0x2F) && (prefix == 0x66 || prefix == 0)) {
        bool spd = prefix == 0x66;  // vucomiss/comiss (+pd forms)
        double a = fp_unpack512(and512(zmm[c.ridx], mask512(128)), 128,
                                spd)[0];
        double b = fp_unpack512(evex_src2(c, 128), 128, spd)[0];
        of = sf = af = false;
        if (std::isnan(a) || std::isnan(b)) zf = pf = cf = true;
        else if (a > b) zf = pf = cf = false;
        else if (a < b) { zf = pf = false; cf = true; }
        else { zf = true; pf = cf = false; }
        return true;
    }
    if ((op == 0x12 || op == 0x16) &&
        (prefix == 0xF2 || prefix == 0xF3)) {
        // vmovsldup (F3 12) / vmovshdup (F3 16) / vmovddup (F2 12)
        if (op == 0x16 && prefix == 0xF2) return false;
        if (prefix == 0xF2) {             // vmovddup (W=1 only)
            if (!c.w) return false;
            auto vals = fp_lanes(evex_src2(c), true);
            std::vector<double> out;
            for (int half = 0; half < width / 128; ++half) {
                out.push_back(vals[half * 2]);
                out.push_back(vals[half * 2]);
            }
            evex_set_dest(c, fp_pack512(out, width, true), 64);
            return true;
        }
        if (c.w) return false;            // sldup/shdup are W=0
        auto vals = fp_lanes(evex_src2(c), false);
        static const int pick_lo[4] = {0, 0, 2, 2};
        static const int pick_hi[4] = {1, 1, 3, 3};
        const int* pick = op == 0x12 ? pick_lo : pick_hi;
        std::vector<double> out;
        for (int half = 0; half < width / 128; ++half)
            for (int i = 0; i < 4; ++i)
                out.push_back(vals[half * 4 + pick[i]]);
        evex_set_dest(c, fp_pack512(out, width, false), 32);
        return true;
    }
    if (op == 0x7B && (prefix == 0xF2 || prefix == 0xF3)) {
        bool spd = prefix == 0xF2;        // vcvtusi2ss/sd
        int size = c.w ? 8 : 4;
        uint64_t src = c.is_reg ? get_reg((int)c.rmv, size, true)
                                : read_int(c.rmv, size);
        uint64_t bits = round_exact_bits(
            false, big_u128(src), 0, spd ? 11 : 8, spd ? 52 : 23,
            c.er < 0 ? 0 : c.er, false);
        evex_scalar_dest(c, bits, spd);
        return true;
    }
    if ((op == 0x78 || op == 0x79) &&
        (prefix == 0xF2 || prefix == 0xF3)) {
        bool spd = prefix == 0xF2;        // vcvtt/cvt ss/sd -> usi
        double val = fp_unpack512(evex_src2(c, 128), 128, spd)[0];
        int size = c.w ? 8 : 4;
        uint64_t result = fp_to_int_bits(
            val, c.er < 0 ? 0 : c.er, op == 0x78, size * 8, false);
        set_reg(c.ridx, result, size, true);
        return true;
    }
    if ((op >= 0x51 && op <= 0x5F) || op == 0xE6 ||
        (op >= 0x78 && op <= 0x7B))
        return evex_fp(c);
    if ((op == 0x14 || op == 0x15) && (prefix == 0 || prefix == 0x66)) {
        bool fpd = prefix == 0x66;  // vunpckl/h ps/pd
        auto a = fp_lanes(evex_src1(c), fpd);
        auto b = fp_lanes(evex_src2(c), fpd);
        int lane_n = fpd ? 2 : 4;
        std::vector<double> out;
        for (int half = 0; half < width / 128; ++half) {
            int base = half * lane_n;
            int seg = op == 0x14 ? base : base + lane_n / 2;
            for (int i = 0; i < lane_n / 2; ++i) {
                out.push_back(a[seg + i]);
                out.push_back(b[seg + i]);
            }
        }
        evex_set_dest(c, fp_pack512(out, width, fpd), fpd ? 64 : 32);
        return true;
    }
    if (op == 0xC2) {  // vcmpps/pd/ss/sd imm8 -> k
        int imm = fetch1() & 31;
        bool scalar = prefix == 0xF2 || prefix == 0xF3;
        bool fpd = prefix == 0x66 || prefix == 0xF2;
        auto a = fp_lanes(evex_src1(c), fpd);
        auto b = fp_lanes(evex_src2(c), fpd);
        uint64_t bits = 0;
        for (size_t i = 0; i < a.size(); ++i)
            if (cmp_pred(imm, a[i], b[i])) bits |= 1ull << i;
        if (scalar) bits &= 1;
        evex_set_dest_k(c, bits);
        return true;
    }
    if (op == 0xC6 && (prefix == 0 || prefix == 0x66)) {  // vshufps/pd
        int imm = fetch1();
        bool fpd = prefix == 0x66;
        auto a = fp_lanes(evex_src1(c), fpd);
        auto b = fp_lanes(evex_src2(c), fpd);
        std::vector<double> out;
        if (fpd) {
            for (int half = 0; half < width / 128; ++half) {
                out.push_back(a[half * 2 + (imm & 1)]);
                out.push_back(b[half * 2 + ((imm >> 1) & 1)]);
            }
        } else {
            for (int half = 0; half < width / 128; ++half) {
                int base = half * 4;
                out.push_back(a[base + (imm & 3)]);
                out.push_back(a[base + ((imm >> 2) & 3)]);
                out.push_back(b[base + ((imm >> 4) & 3)]);
                out.push_back(b[base + ((imm >> 6) & 3)]);
            }
        }
        evex_set_dest(c, fp_pack512(out, width, fpd), fpd ? 64 : 32);
        return true;
    }
    if (op == 0x70) {  // vpshufd/hw/lw imm8
        int imm = fetch1();
        Vec512 src = evex_src2(c), r;
        if (prefix == 0x66) {
            for (int half = 0; half < width / 128; ++half)
                for (int i = 0; i < 4; ++i)
                    sl(r, half * 4 + i, 32,
                       gl(src, half * 4 + ((imm >> (2 * i)) & 3), 32));
            evex_set_dest(c, r, 32);
        } else if (prefix == 0xF2 || prefix == 0xF3) {
            r = src;
            for (int half = 0; half < width / 128; ++half) {
                int base = half * 8 + (prefix == 0xF3 ? 4 : 0);
                for (int i = 0; i < 4; ++i)
                    sl(r, base + i, 16,
                       gl(src, base + ((imm >> (2 * i)) & 3), 16));
            }
            evex_set_dest(c, r, 16);
        } else {
            return false;
        }
        return true;
    }
    if (op == 0x71 || op == 0x72 || op == 0x73) {  // shift imm groups
        int imm = fetch1();
        int digit = c.ridx & 7;
        int lane = op == 0x71 ? 16 : op == 0x72 ? 32 : 64;
        Vec512 src = evex_src2(c), result;
        if ((digit == 0 || digit == 1) && prefix == 0x66 &&
            op == 0x72) {
            // vprord/q (/0) vprold/q (/1), W selects d/q; dest
            // is src1 (vvvv)
            lane = c.w ? 64 : 32;
            int count = imm & (lane - 1);
            for (int i = 0; i < width / lane; ++i) {
                uint64_t v = gl(src, i, lane), r;
                if (!count) r = v;
                else if (digit == 1)
                    r = ((v << count) | (v >> ((lane - count) % lane))) &
                        mask_bits(lane);
                else
                    r = ((v >> count) | (v << ((lane - count) % lane))) &
                        mask_bits(lane);
                sl(result, i, lane, r);
            }
            int saved = c.ridx;
            c.ridx = c.src1;
            evex_set_dest(c, result, lane);
            c.ridx = saved;
            return true;
        }
        if (prefix != 0x66) return false;
        if (op == 0x73 && (digit == 3 || digit == 7)) {
            // vpsrldq / vpslldq (per-128-bit chunk byte shift)
            for (int half = 0; half < width / 128; ++half) {
                uint8_t chunk[16] = {};
                if (imm < 16) {
                    const uint8_t* s =
                        reinterpret_cast<const uint8_t*>(src.w) + half * 16;
                    if (digit == 3)
                        std::memcpy(chunk, s + imm, 16 - imm);
                    else
                        std::memcpy(chunk + imm, s, 16 - imm);
                }
                std::memcpy(reinterpret_cast<uint8_t*>(result.w) + half * 16,
                            chunk, 16);
            }
        } else if (digit == 2 || digit == 4 || digit == 6) {
            for (int i = 0; i < width / lane; ++i) {
                uint64_t r;
                if (digit == 2)
                    r = imm >= lane ? 0 : gl(src, i, lane) >> imm;
                else if (digit == 4)
                    r = (uint64_t)(gls(src, i, lane) >>
                                   std::min(imm, lane - 1)) &
                        mask_bits(lane);
                else
                    r = imm >= lane ? 0
                                    : (gl(src, i, lane) << imm) &
                                          mask_bits(lane);
                sl(result, i, lane, r);
            }
        } else {
            return false;
        }
        int saved = c.ridx;
        c.ridx = c.src1;
        evex_set_dest(c, result, lane);
        c.ridx = saved;
        return true;
    }
    if (op == 0x6E && prefix == 0x66) {  // vmovd/q xmm, r/m
        int size = c.w ? 8 : 4;
        uint64_t src = c.is_reg ? get_reg((int)c.rmv, size, true)
                                : read_int(c.rmv, size);
        zmm[c.ridx] = Vec512{};
        zmm[c.ridx].w[0] = src;
        return true;
    }
    if (op == 0x7E && prefix == 0x66) {  // vmovd/q r/m, xmm
        int size = c.w ? 8 : 4;
        uint64_t low = gl(zmm[c.ridx], 0, size * 8);
        if (c.is_reg) set_reg((int)c.rmv, low, size, true);
        else write_int(c.rmv, low, size);
        return true;
    }
    if (op == 0x7E && prefix == 0xF3) {  // vmovq xmm, r/m64
        uint64_t src = c.is_reg ? zmm[c.rmv].w[0] : read_int(c.rmv, 8);
        zmm[c.ridx] = Vec512{};
        zmm[c.ridx].w[0] = src;
        return true;
    }
    if (op == 0xD6 && prefix == 0x66) {  // vmovq r/m64, xmm
        uint64_t low = zmm[c.ridx].w[0];
        if (c.is_reg) {
            zmm[c.rmv] = Vec512{};
            zmm[c.rmv].w[0] = low;
        } else {
            write_int(c.rmv, low, 8);
        }
        return true;
    }
    if (prefix == 0x66) return evex_packed_int(c);
    return false;
}

bool X86::evex_fp(EvexCtx& c) {
    int prefix = c.prefix, width = c.width, op = c.op;
    int er = c.er < 0 ? 0 : c.er;
    if (op == 0x5B || op == 0xE6 || (op >= 0x78 && op <= 0x7B)) {
        // Packed integer<->FP converts (Python _EVEX_CONVERTS):
        // vcvt(t)(u)dq/qq<->ps/pd, exact single rounding under
        // the embedded-rounding mode, writemask per dest lane,
        // embedded broadcast of the source element.  role: 0 =
        // LL width is both operands, 1 = dest (source half as
        // wide), 2 = source (dest half as wide).
        struct Conv { bool i2f; int src_lane, dst_lane;
                      bool signed_lane, trunc; int role; };
        const Conv* spec = nullptr;
        static const Conv kDq2ps{true, 32, 32, true, false, 0};
        static const Conv kQq2ps{true, 64, 32, true, false, 2};
        static const Conv kDq2pd{true, 32, 64, true, false, 1};
        static const Conv kQq2pd{true, 64, 64, true, false, 0};
        static const Conv kUdq2ps{true, 32, 32, false, false, 0};
        static const Conv kUdq2pd{true, 32, 64, false, false, 1};
        static const Conv kUqq2ps{true, 64, 32, false, false, 2};
        static const Conv kUqq2pd{true, 64, 64, false, false, 0};
        static const Conv kPs2dq{false, 32, 32, true, false, 0};
        static const Conv kTps2dq{false, 32, 32, true, true, 0};
        static const Conv kPd2dq{false, 64, 32, true, false, 2};
        static const Conv kTpd2dq{false, 64, 32, true, true, 2};
        static const Conv kPs2udq{false, 32, 32, false, false, 0};
        static const Conv kTps2udq{false, 32, 32, false, true, 0};
        static const Conv kPd2udq{false, 64, 32, false, false, 2};
        static const Conv kTpd2udq{false, 64, 32, false, true, 2};
        static const Conv kPs2qq{false, 32, 64, true, false, 1};
        static const Conv kTps2qq{false, 32, 64, true, true, 1};
        static const Conv kPd2qq{false, 64, 64, true, false, 0};
        static const Conv kTpd2qq{false, 64, 64, true, true, 0};
        static const Conv kPs2uqq{false, 32, 64, false, false, 1};
        static const Conv kTps2uqq{false, 32, 64, false, true, 1};
        static const Conv kPd2uqq{false, 64, 64, false, false, 0};
        static const Conv kTpd2uqq{false, 64, 64, false, true, 0};
        int pp = c.pp;
        if (op == 0x5B && pp == 0) spec = c.w ? &kQq2ps : &kDq2ps;
        else if (op == 0x5B && pp == 1 && !c.w) spec = &kPs2dq;
        else if (op == 0x5B && pp == 2 && !c.w) spec = &kTps2dq;
        else if (op == 0xE6 && pp == 2) spec = c.w ? &kQq2pd : &kDq2pd;
        else if (op == 0xE6 && pp == 3 && c.w) spec = &kPd2dq;
        else if (op == 0xE6 && pp == 1 && c.w) spec = &kTpd2dq;
        else if (op == 0x7A && pp == 3)
            spec = c.w ? &kUqq2ps : &kUdq2ps;
        else if (op == 0x7A && pp == 2)
            spec = c.w ? &kUqq2pd : &kUdq2pd;
        else if (op == 0x79 && pp == 0)
            spec = c.w ? &kPd2udq : &kPs2udq;
        else if (op == 0x78 && pp == 0)
            spec = c.w ? &kTpd2udq : &kTps2udq;
        else if (op == 0x7B && pp == 1)
            spec = c.w ? &kPd2qq : &kPs2qq;
        else if (op == 0x7A && pp == 1)
            spec = c.w ? &kTpd2qq : &kTps2qq;
        else if (op == 0x79 && pp == 1)
            spec = c.w ? &kPd2uqq : &kPs2uqq;
        else if (op == 0x78 && pp == 1)
            spec = c.w ? &kTpd2uqq : &kTps2uqq;
        if (!spec) return false;
        int src_width = spec->role == 1 ? width / 2 : width;
        int dst_width = spec->role == 2 ? width / 2 : width;
        Vec512 src = evex_src2(c, src_width), r;
        if (spec->i2f) {
            int exp_bits = spec->dst_lane == 64 ? 11 : 8;
            int frac_bits = spec->dst_lane == 64 ? 52 : 23;
            for (int i = 0; i < src_width / spec->src_lane; ++i) {
                uint64_t raw = gl(src, i, spec->src_lane);
                bool sign = spec->signed_lane &&
                            (raw >> (spec->src_lane - 1)) & 1;
                uint64_t mag = sign
                    ? (0ull - raw) & mask_bits(spec->src_lane)
                    : raw;
                sl(r, i, spec->dst_lane,
                   round_exact_bits(sign, big_u128(mag), 0, exp_bits,
                                    frac_bits, er, false));
            }
        } else {
            auto vals = fp_unpack512(src, src_width,
                                     spec->src_lane == 64);
            for (size_t i = 0; i < vals.size(); ++i)
                sl(r, (int)i, spec->dst_lane,
                   fp_to_int_bits(vals[i], er, spec->trunc,
                                  spec->dst_lane,
                                  spec->signed_lane));
        }
        evex_set_dest(c, r, spec->dst_lane, dst_width);
        return true;
    }
    if (op >= 0x54 && op <= 0x57) {  // vand/andn/or/xor ps/pd
        if (prefix != 0 && prefix != 0x66) return false;
        Vec512 a = evex_src1(c), b = evex_src2(c), r;
        for (int i = 0; i < 8; ++i) {
            if (op == 0x54) r.w[i] = a.w[i] & b.w[i];
            else if (op == 0x55) r.w[i] = ~a.w[i] & b.w[i];
            else if (op == 0x56) r.w[i] = a.w[i] | b.w[i];
            else r.w[i] = a.w[i] ^ b.w[i];
        }
        evex_set_dest(c, r, c.w ? 64 : 32);
        return true;
    }
    if (op == 0x5A) {  // converts
        if (prefix == 0) {  // vcvtps2pd
            auto vals = fp_unpack512(evex_src2(c, width / 2), width / 2,
                                     false);
            evex_set_dest(c, fp_pack512(vals, width, true), 64);
        } else if (prefix == 0x66) {  // vcvtpd2ps
            int out_w = width / 2;
            if (er) {
                Vec512 src = evex_src2(c), r;
                for (int i = 0; i < width / 64; ++i) {
                    uint64_t xb = gl(src, i, 64);
                    FpParts p = fp_parts(xb, true);
                    uint64_t bits =
                        p.nan ? 0x7FC00000ull
                        : p.inf ? ((p.sign ? 0x80000000ull : 0) |
                                   0x7F800000ull)
                                : round_exact_bits(p.sign,
                                                   big_u128(p.mant),
                                                   p.exp, 8, 23, er,
                                                   p.sign);
                    sl(r, i, 32, bits);
                }
                evex_set_dest(c, r, 32, out_w);
                return true;
            }
            auto vals = fp_unpack512(evex_src2(c), width, true);
            evex_set_dest(c, fp_pack512(vals, out_w, false), 32, out_w);
        } else if (prefix == 0xF3) {  // vcvtss2sd
            double val = fp_unpack512(evex_src2(c, 128), 128, false)[0];
            evex_scalar_dest(c, bits_of(val), true);
        } else {  // vcvtsd2ss
            uint64_t xb = gl(evex_src2(c, 128), 0, 64);
            if (er) {
                FpParts p = fp_parts(xb, true);
                uint64_t bits =
                    p.nan ? 0x7FC00000ull
                    : p.inf ? ((p.sign ? 0x80000000ull : 0) |
                               0x7F800000ull)
                            : round_exact_bits(p.sign, big_u128(p.mant),
                                               p.exp, 8, 23, er,
                                               p.sign);
                evex_scalar_dest(c, bits, false);
            } else {
                double val = f64_of(xb);
                evex_scalar_dest(c, bits_of((float)val), false);
            }
        }
        return true;
    }
    if (op == 0x52 || op == 0x53) {  // vrsqrt14 / vrcp14 ps/ss
        if (prefix != 0 && prefix != 0xF3) return false;
        bool scalar = prefix == 0xF3;
        auto vals = fp_unpack512(evex_src2(c), width, false);
        std::vector<double> out;
        for (double y : vals) {
            double r;
            if (op == 0x52)
                r = y > 0 ? 1.0 / std::sqrt(y)
                          : (y == 0 ? std::numeric_limits<double>::infinity()
                                    : nan_pos());
            else
                r = y != 0 ? 1.0 / y
                           : std::copysign(
                                 std::numeric_limits<double>::infinity(), y);
            out.push_back(r);
        }
        Vec512 result = fp_pack512(out, width, false);
        if (scalar) evex_scalar_dest(c, (uint32_t)result.w[0], false);
        else evex_set_dest(c, result, 32);
        return true;
    }
    bool pd = prefix == 0x66 || prefix == 0xF2;
    bool scalar = prefix == 0xF2 || prefix == 0xF3;
    if (op != 0x51 && op != 0x58 && op != 0x59 && op != 0x5C && op != 0x5D &&
        op != 0x5E && op != 0x5F)
        return false;
    if (er && (op == 0x51 || op == 0x58 || op == 0x59 ||
               op == 0x5C || op == 0x5E)) {
        // directed arith/sqrt on raw lane bits, exact
        Vec512 av = evex_src1(c), bv = evex_src2(c), r;
        int lane = pd ? 64 : 32;
        int arith = op == 0x58 ? 0 : op == 0x5C ? 1
                    : op == 0x59 ? 2 : 3;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t bits = op == 0x51
                                ? fp_sqrt_lane_bits(gl(bv, i, lane),
                                                    pd, er)
                                : fp_arith_lane_bits(arith,
                                                     gl(av, i, lane),
                                                     gl(bv, i, lane),
                                                     pd, er);
            sl(r, i, lane, bits);
        }
        if (scalar)
            evex_scalar_dest(c, gl(r, 0, lane), pd);
        else
            evex_set_dest(c, r, lane);
        return true;
    }
    auto a = fp_unpack512(evex_src1(c), width, pd);
    auto b = fp_unpack512(evex_src2(c), width, pd);
    std::vector<double> out;
    for (size_t i = 0; i < a.size(); ++i) {
        double x = a[i], y = b[i], r;
        if (op == 0x51) r = y >= 0 ? std::sqrt(y) : nan_pos();
        else if (op == 0x58) r = canon_arith_nan(x + y);
        else if (op == 0x59) r = canon_arith_nan(x * y);
        else if (op == 0x5C) r = canon_arith_nan(x - y);
        else if (op == 0x5D) {
            r = x < y ? x : y;
            if (std::isnan(x) || std::isnan(y)) r = y;
        } else if (op == 0x5E) {
            if (y == 0)
                r = x == 0 ? nan_pos()
                           : std::copysign(
                                 std::numeric_limits<double>::infinity(), x) *
                                 std::copysign(1.0, y);
            else
                r = canon_arith_nan(x / y);
        } else {
            r = x > y ? x : y;
            if (std::isnan(x) || std::isnan(y)) r = y;
        }
        out.push_back(r);
    }
    Vec512 result = fp_pack512(out, width, pd);
    if (scalar)
        evex_scalar_dest(c, gl(result, 0, pd ? 64 : 32), pd);
    else
        evex_set_dest(c, result, pd ? 64 : 32);
    return true;
}

bool X86::evex_packed_int(EvexCtx& c) {
    int width = c.width, op = c.op;
    Vec512 a = evex_src1(c), b = evex_src2(c);
    auto lane_op = [&](int lane, auto fn, bool sign = false) {
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            int64_t x = sign ? gls(a, i, lane) : (int64_t)gl(a, i, lane);
            int64_t y = sign ? gls(b, i, lane) : (int64_t)gl(b, i, lane);
            sl(r, i, lane, (uint64_t)fn(x, y) & mask_bits(lane));
        }
        return r;
    };
    // compares to k: vpcmpeq b/w/d/q, vpcmpgt b/w/d/q
    int cmp_lane = 0;
    bool cmp_gt = false;
    switch (op) {
        case 0x74: cmp_lane = 8; break;
        case 0x75: cmp_lane = 16; break;
        case 0x76: cmp_lane = 32; break;
        case 0x29: cmp_lane = 64; break;
        case 0x64: cmp_lane = 8; cmp_gt = true; break;
        case 0x65: cmp_lane = 16; cmp_gt = true; break;
        case 0x66: cmp_lane = 32; cmp_gt = true; break;
        case 0x37: cmp_lane = 64; cmp_gt = true; break;
        default: break;
    }
    if (cmp_lane) {
        uint64_t bits = 0;
        for (int i = 0; i < width / cmp_lane; ++i) {
            int64_t x = gls(a, i, cmp_lane), y = gls(b, i, cmp_lane);
            if (cmp_gt ? x > y : x == y) bits |= 1ull << i;
        }
        evex_set_dest_k(c, bits);
        return true;
    }
    // simple lane ops (Python `simple` table)
    int lane = 0;
    Vec512 result;
    auto set = [&](int l, const Vec512& v) { lane = l; result = v; };
    switch (op) {
        case 0xDB: case 0xDF: case 0xEB: case 0xEF: {
            Vec512 r;
            for (int i = 0; i < 8; ++i)
                r.w[i] = op == 0xDB ? a.w[i] & b.w[i]
                         : op == 0xDF ? ~a.w[i] & b.w[i]
                         : op == 0xEB ? a.w[i] | b.w[i]
                                      : a.w[i] ^ b.w[i];
            set(c.w ? 64 : 32, r);
            break;
        }
        case 0xFC: set(8, lane_op(8, [](int64_t x, int64_t y) { return x + y; })); break;
        case 0xFD: set(16, lane_op(16, [](int64_t x, int64_t y) { return x + y; })); break;
        case 0xFE: set(32, lane_op(32, [](int64_t x, int64_t y) { return x + y; })); break;
        case 0xD4: {
            Vec512 r;
            for (int i = 0; i < width / 64; ++i)
                sl(r, i, 64, gl(a, i, 64) + gl(b, i, 64));
            set(64, r);
            break;
        }
        case 0xF8: set(8, lane_op(8, [](int64_t x, int64_t y) { return x - y; })); break;
        case 0xF9: set(16, lane_op(16, [](int64_t x, int64_t y) { return x - y; })); break;
        case 0xFA: set(32, lane_op(32, [](int64_t x, int64_t y) { return x - y; })); break;
        case 0xFB: {
            Vec512 r;
            for (int i = 0; i < width / 64; ++i)
                sl(r, i, 64, gl(a, i, 64) - gl(b, i, 64));
            set(64, r);
            break;
        }
        case 0xEC: set(8, lane_op(8, [](int64_t x, int64_t y) { return sat_lane(x + y, 8, true); }, true)); break;
        case 0xED: set(16, lane_op(16, [](int64_t x, int64_t y) { return sat_lane(x + y, 16, true); }, true)); break;
        case 0xDC: set(8, lane_op(8, [](int64_t x, int64_t y) { return sat_lane(x + y, 8, false); })); break;
        case 0xDD: set(16, lane_op(16, [](int64_t x, int64_t y) { return sat_lane(x + y, 16, false); })); break;
        case 0xE8: set(8, lane_op(8, [](int64_t x, int64_t y) { return sat_lane(x - y, 8, true); }, true)); break;
        case 0xE9: set(16, lane_op(16, [](int64_t x, int64_t y) { return sat_lane(x - y, 16, true); }, true)); break;
        case 0xD8: set(8, lane_op(8, [](int64_t x, int64_t y) { return sat_lane(x - y, 8, false); })); break;
        case 0xD9: set(16, lane_op(16, [](int64_t x, int64_t y) { return sat_lane(x - y, 16, false); })); break;
        case 0xD5: set(16, lane_op(16, [](int64_t x, int64_t y) { return (x * y) & 0xFFFF; }, true)); break;
        case 0xE5: set(16, lane_op(16, [](int64_t x, int64_t y) { return (x * y) >> 16; }, true)); break;
        case 0xE4: set(16, lane_op(16, [](int64_t x, int64_t y) { return (x * y) >> 16; })); break;
        case 0xE0: set(8, lane_op(8, [](int64_t x, int64_t y) { return (x + y + 1) >> 1; })); break;
        case 0xE3: set(16, lane_op(16, [](int64_t x, int64_t y) { return (x + y + 1) >> 1; })); break;
        case 0xDA: set(8, lane_op(8, [](int64_t x, int64_t y) { return std::min(x, y); })); break;
        case 0xDE: set(8, lane_op(8, [](int64_t x, int64_t y) { return std::max(x, y); })); break;
        case 0xEA: set(16, lane_op(16, [](int64_t x, int64_t y) { return std::min(x, y); }, true)); break;
        case 0xEE: set(16, lane_op(16, [](int64_t x, int64_t y) { return std::max(x, y); }, true)); break;
        default: break;
    }
    if (lane) {
        evex_set_dest(c, result, lane);
        return true;
    }
    if (op == 0x60 || op == 0x61 || op == 0x62 || op == 0x6C || op == 0x68 ||
        op == 0x69 || op == 0x6A || op == 0x6D) {  // vpunpckl/h
        int l = op == 0x60 || op == 0x68 ? 8
                : op == 0x61 || op == 0x69 ? 16
                : op == 0x62 || op == 0x6A ? 32
                                           : 64;
        bool low = op <= 0x62 || op == 0x6C;
        int per = 128 / l;
        Vec512 r;
        int out_i = 0;
        for (int base = 0; base < width / l; base += per) {
            int seg = low ? base : base + per / 2;
            for (int i = 0; i < per / 2; ++i) {
                sl(r, out_i++, l, gl(a, seg + i, l));
                sl(r, out_i++, l, gl(b, seg + i, l));
            }
        }
        evex_set_dest(c, r, l);
        return true;
    }
    if (op == 0x63 || op == 0x67 || op == 0x6B) {  // vpacksswb/uswb/ssdw
        int src_lane = op == 0x6B ? 32 : 16;
        int dst_lane = src_lane / 2;
        Vec512 r;
        int out_i = 0;
        for (int base = 0; base < width; base += 128) {
            for (const Vec512* val : {&a, &b}) {
                int lanes = 128 / src_lane;
                int start = base / src_lane;
                for (int i = 0; i < lanes; ++i)
                    sl(r, out_i++, dst_lane,
                       (uint64_t)sat_lane(gls(*val, start + i, src_lane),
                                          dst_lane, op != 0x67) &
                           mask_bits(dst_lane));
            }
        }
        evex_set_dest(c, r, dst_lane);
        return true;
    }
    if (op == 0xD1 || op == 0xD2 || op == 0xD3 || op == 0xE1 || op == 0xE2 ||
        op == 0xF1 || op == 0xF2 || op == 0xF3) {  // variable-count shifts
        int l = op == 0xD1 || op == 0xE1 || op == 0xF1 ? 16
                : op == 0xD2 || op == 0xE2 || op == 0xF2 ? 32
                                                         : 64;
        uint64_t count = b.w[0];
        bool sign = op == 0xE1 || op == 0xE2;
        Vec512 r;
        for (int i = 0; i < width / l; ++i) {
            uint64_t out;
            if (op == 0xD1 || op == 0xD2 || op == 0xD3)
                out = count >= (uint64_t)l ? 0 : gl(a, i, l) >> count;
            else if (sign)
                out = (uint64_t)(gls(a, i, l) >>
                                 std::min<uint64_t>(count, l - 1)) &
                      mask_bits(l);
            else
                out = count >= (uint64_t)l
                          ? 0
                          : (gl(a, i, l) << count) & mask_bits(l);
            sl(r, i, l, out);
        }
        evex_set_dest(c, r, l);
        return true;
    }
    if (op == 0xF4) {  // vpmuludq
        Vec512 r;
        for (int i = 0; i < width / 64; ++i)
            sl(r, i, 64, gl(a, 2 * i, 32) * gl(b, 2 * i, 32));
        evex_set_dest(c, r, 64);
        return true;
    }
    if (op == 0xF5) {  // vpmaddwd
        Vec512 r;
        for (int i = 0; i < width / 32; ++i)
            sl(r, i, 32,
               (uint64_t)(gls(a, 2 * i, 16) * gls(b, 2 * i, 16) +
                          gls(a, 2 * i + 1, 16) * gls(b, 2 * i + 1, 16)) &
                   0xFFFFFFFFull);
        evex_set_dest(c, r, 32);
        return true;
    }
    if (op == 0xF6) {  // vpsadbw
        Vec512 r;
        for (int base = 0; base < width / 8; base += 8) {
            int sum = 0;
            for (int i = 0; i < 8; ++i)
                sum += std::abs((int)gl(a, base + i, 8) -
                                (int)gl(b, base + i, 8));
            sl(r, base / 2, 16, sum);
        }
        evex_set_dest(c, r, 16);
        return true;
    }
    return false;
}

bool X86::evex_38(EvexCtx& c) {
    int prefix = c.prefix, width = c.width, op = c.op;
    if (prefix == 0x66 && op == 0xCF && !c.w) {
        // GFNI vgf2p8mulb (66 0F38 CF, W=0), byte writemask
        Vec512 a = evex_src1(c), b = evex_src2(c), r;
        gfni_exec_bytes(0, reinterpret_cast<const uint8_t*>(a.w),
                        reinterpret_cast<const uint8_t*>(b.w),
                        reinterpret_cast<uint8_t*>(r.w), width / 8, 0);
        evex_set_dest(c, r, 8);
        return true;
    }
    if (prefix == 0xF2 && op == 0x68) {
        // vp2intersectd/q k+1, src1, src2/m/bcst (Python
        // _evex_38): ModRM reg names an even/odd k pair (low
        // bit dropped); aaa/z must be 0, reg above k7 is #UD.
        if (c.mask || c.zeroing || c.ridx > 7) return false;
        int lane = c.w ? 64 : 32;
        Vec512 a = evex_src1(c), b = evex_src2(c);
        uint64_t bits1 = 0, bits2 = 0;
        for (int i = 0; i < width / lane; ++i)
            for (int j = 0; j < width / lane; ++j)
                if (gl(a, i, lane) == gl(b, j, lane)) {
                    bits1 |= 1ull << i;
                    bits2 |= 1ull << j;
                }
        int base = c.ridx & ~1;
        k[base] = bits1;
        k[base + 1] = bits2;
        return true;
    }
    if (op == 0xDA && (prefix == 0xF2 || prefix == 0xF3) && !c.w) {
        // vsm4rnds4/vsm4key4 EVEX forms (AVX10-gated on
        // hardware; executed here, AVX10 unadvertised): no
        // writemask, zeroing or broadcast.
        if (c.mask || c.zeroing || c.broadcast) return false;
        Vec512 a = evex_src1(c), b = evex_src2(c), r;
        sm4_exec(prefix == 0xF3,
                 reinterpret_cast<const uint8_t*>(a.w),
                 reinterpret_cast<const uint8_t*>(b.w),
                 reinterpret_cast<uint8_t*>(r.w), width / 8);
        evex_set_dest(c, r, 32);
        return true;
    }
    if (prefix == 0x66 && op >= 0x96 && op <= 0xBF && (op & 0x0F) >= 0x6) {
        bool pd = c.w != 0;  // EVEX FMA
        bool scalar = (op & 0x0F) == 0x9 || (op & 0x0F) == 0xB ||
                      (op & 0x0F) == 0xD || (op & 0x0F) == 0xF;
        std::vector<double> out;
        if (!fma_exec(op, fp_unpack512(evex_dest_old(c), width, pd),
                      fp_unpack512(evex_src1(c), width, pd),
                      fp_unpack512(evex_src2(c), width, pd), pd, out,
                      c.er < 0 ? 0 : c.er))
            return false;
        Vec512 result = fp_pack512(out, width, pd);
        if (scalar)
            evex_scalar_dest(c, gl(result, 0, pd ? 64 : 32), pd);
        else
            evex_set_dest(c, result, pd ? 64 : 32);
        return true;
    }
    if (prefix == 0x66 && op >= 0xDB && op <= 0xDF) {  // VAES
        Vec512 a = evex_src1(c), b = evex_src2(c), r;
        for (int base = 0; base < width / 8; base += 16)
            aes_round128(reinterpret_cast<const uint8_t*>(a.w) + base,
                         reinterpret_cast<const uint8_t*>(b.w) + base, op,
                         reinterpret_cast<uint8_t*>(r.w) + base);
        evex_set_dest(c, r, 32);
        return true;
    }
    if (prefix != 0x66) {
        // vpmov*2m / vpmovm2* / down-converts (F3): 10-15 unsigned-
        // saturating, 20-25 signed-saturating, 30-35 truncating
        if (prefix == 0xF3 &&
            ((op >= 0x10 && op <= 0x15) || (op >= 0x20 && op <= 0x25) ||
             op == 0x28 || op == 0x29 ||
             (op >= 0x30 && op <= 0x35) || op == 0x38 || op == 0x39))
            return evex_pmov(c);
        // VNNI-INT8: pp selects signedness (none buud, F3 bsud,
        // F2 bssd); 0x51 saturates.  W must be 0.
        if ((op == 0x50 || op == 0x51) && !c.w) {
            int kind = prefix == 0 ? VN_BUUD
                       : prefix == 0xF3 ? VN_BSUD
                       : prefix == 0xF2 ? VN_BSSD : -1;
            if (kind < 0) return false;
            evex_set_dest(c,
                          vnni_dot(evex_dest_old(c), evex_src1(c),
                                   evex_src2(c), width, kind, op == 0x51),
                          32);
            return true;
        }
        if (prefix == 0xF3 && op == 0x52 && !c.w) {  // vdpbf16ps
            evex_set_dest(c,
                          bf16_dot(evex_dest_old(c), evex_src1(c),
                                   evex_src2(c), width),
                          32);
            return true;
        }
        if (op == 0x72 && !c.w && (prefix == 0xF3 || prefix == 0xF2)) {
            Vec512 src2 = evex_src2(c), r;
            if (prefix == 0xF3) {
                // vcvtneps2bf16: LL gives source width, bf16 result
                // is half as wide in the low half
                for (int i = 0; i < width / 32; ++i)
                    sl(r, i, 16, f32_to_bf16((uint32_t)gl(src2, i, 32)));
                evex_set_dest(c, r, 16, width / 2);
            } else {
                // vcvtne2ps2bf16: src2 -> low half, src1 -> high
                Vec512 src1 = evex_src1(c);
                for (int i = 0; i < width / 32; ++i) {
                    sl(r, i, 16, f32_to_bf16((uint32_t)gl(src2, i, 32)));
                    sl(r, width / 32 + i, 16,
                       f32_to_bf16((uint32_t)gl(src1, i, 32)));
                }
                evex_set_dest(c, r, 16);
            }
            return true;
        }
        if (prefix == 0xF3 && (op == 0x26 || op == 0x27)) {
            // vptestnm b/w (26) and d/q (27) -> k
            int lane = op == 0x26 ? (c.w ? 16 : 8) : (c.w ? 64 : 32);
            Vec512 a = evex_src1(c), b = evex_src2(c);
            uint64_t bits = 0;
            for (int i = 0; i < width / lane; ++i)
                if (!(gl(a, i, lane) & gl(b, i, lane))) bits |= 1ull << i;
            evex_set_dest_k(c, bits);
            return true;
        }
        return false;
    }
    // ---- compress / expand (dest/source roles swap for compress).
    // Before the generic src1/src2 load: compress must not read the
    // destination memory, expand reads only the needed elements.
    if (op == 0x62 || op == 0x63 || (op >= 0x88 && op <= 0x8B)) {
        int lane = (op == 0x62 || op == 0x63) ? (c.w ? 16 : 8)
                                              : (c.w ? 64 : 32);
        int count = width / lane;
        uint64_t mask_bits =
            c.mask ? k[c.mask] : (count >= 64 ? ~0ull : (1ull << count) - 1);
        if (op == 0x63 || op == 0x8A || op == 0x8B) {  // compress
            Vec512 src = and512(zmm[c.ridx], mask512(width));
            uint64_t packed[64];
            int n = 0;
            for (int i = 0; i < count; ++i)
                if ((mask_bits >> i) & 1) packed[n++] = gl(src, i, lane);
            if (c.is_reg) {
                Vec512 r;
                for (int i = 0; i < n; ++i) sl(r, i, lane, packed[i]);
                zmm[c.rmv] = r;
            } else {
                for (int i = 0; i < n; ++i)
                    write_int(c.rmv + i * (lane / 8), packed[i], lane / 8);
            }
            return true;
        }
        // expand: masked dest lanes take sequential source elements;
        // writemask merging in evex_set_dest preserves masked-off
        // dest lanes (zeroing clears them), as in Python.
        int need = 0;
        for (int i = 0; i < count; ++i)
            if ((mask_bits >> i) & 1) ++need;
        Vec512 src;
        if (c.is_reg) {
            src = and512(zmm[c.rmv], mask512(width));
        } else if (need) {
            read(c.rmv, reinterpret_cast<uint8_t*>(src.w),
                 need * (lane / 8));
        }
        Vec512 r;
        int j = 0;
        for (int i = 0; i < count; ++i)
            if ((mask_bits >> i) & 1) sl(r, i, lane, gl(src, j++, lane));
        evex_set_dest(c, r, lane);
        return true;
    }
    Vec512 a = evex_src1(c), b = evex_src2(c);
    auto lane_op = [&](int lane, auto fn, bool sign = false) {
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            int64_t x = sign ? gls(a, i, lane) : (int64_t)gl(a, i, lane);
            int64_t y = sign ? gls(b, i, lane) : (int64_t)gl(b, i, lane);
            sl(r, i, lane, (uint64_t)fn(x, y) & mask_bits(lane));
        }
        return r;
    };
    if (op >= 0x50 && op <= 0x53 && !c.w) {  // VNNI vpdpbusd/wssd
        int kind = op <= 0x51 ? VN_BUSD : VN_WSSD;
        evex_set_dest(c, vnni_dot(evex_dest_old(c), a, b, width, kind,
                                  op == 0x51 || op == 0x53),
                      32);
        return true;
    }
    if (op == 0x54) {  // vpopcntb/w (VBMI2)
        int lane = c.w ? 16 : 8;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i)
            sl(r, i, lane, (uint64_t)__builtin_popcountll(gl(b, i, lane)));
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x83 && c.w) {  // vpmultishiftqb (VBMI)
        Vec512 r;
        for (int i = 0; i < width / 8; ++i)
            sl(r, i, 8,
               (gl(a, i / 8, 64) >> (gl(b, i, 8) & 63)) & 0xFF);
        evex_set_dest(c, r, 8);
        return true;
    }
    if (op == 0x8F && !c.w) {  // vpshufbitqmb -> k (VBMI)
        uint64_t bits = 0;
        for (int i = 0; i < width / 8; ++i)
            if ((gl(a, i / 8, 64) >> (gl(b, i, 8) & 63)) & 1)
                bits |= 1ull << i;
        evex_set_dest_k(c, bits);
        return true;
    }
    if (op >= 0x70 && op <= 0x73) {
        // vpshldv/vpshrdv w/d/q (VBMI2): dest is one funnel half,
        // src1 the other, src2 the per-element counts (mod lane).
        int lane = (op == 0x70 || op == 0x72) ? 16 : (c.w ? 64 : 32);
        if ((op == 0x70 || op == 0x72) && !c.w) return false;
        Vec512 dest = evex_dest_old(c), r;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t d = gl(dest, i, lane), s1 = gl(a, i, lane);
            int cnt = (int)(gl(b, i, lane) & (lane - 1));
            uint64_t out = d;
            if (cnt) {
                if (op == 0x70 || op == 0x71)  // shld: dest on top
                    out = (d << cnt) | (s1 >> ((lane - cnt) % lane));
                else                            // shrd: dest below
                    out = (d >> cnt) | (s1 << ((lane - cnt) % lane));
            }
            sl(r, i, lane, out & mask_bits(lane));
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0xB4 || op == 0xB5) && c.w) {  // vpmadd52l/huq (IFMA)
        Vec512 dest = evex_dest_old(c), r;
        const uint64_t mask52 = (1ull << 52) - 1;
        for (int i = 0; i < width / 64; ++i) {
            __uint128_t prod = (__uint128_t)(gl(a, i, 64) & mask52) *
                               (gl(b, i, 64) & mask52);
            uint64_t add = op == 0xB4 ? (uint64_t)prod
                                      : (uint64_t)(prod >> 52);
            sl(r, i, 64, gl(dest, i, 64) + add);
        }
        evex_set_dest(c, r, 64);
        return true;
    }
    if (op == 0xC4) {  // vpconflictd/q (CD)
        int lane = c.w ? 64 : 32;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t bits = 0;
            for (int j = 0; j < i; ++j)
                if (gl(b, j, lane) == gl(b, i, lane)) bits |= 1ull << j;
            sl(r, i, lane, bits);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x00) {  // vpshufb
        if (c.w) return false;
        Vec512 r;
        for (int base = 0; base < width / 8; base += 16)
            for (int i = 0; i < 16; ++i) {
                uint64_t idx = gl(b, base + i, 8);
                sl(r, base + i, 8,
                   idx & 0x80 ? 0 : gl(a, base + (idx & 15), 8));
            }
        evex_set_dest(c, r, 8);
        return true;
    }
    if (op == 0x0C || op == 0x0D) {  // vpermilps/pd reg control
        Vec512 r;
        if (op == 0x0C) {
            for (int half = 0; half < width / 128; ++half)
                for (int i = 0; i < 4; ++i)
                    sl(r, half * 4 + i, 32,
                       gl(a, half * 4 + (gl(b, half * 4 + i, 32) & 3), 32));
            evex_set_dest(c, r, 32);
        } else {
            for (int half = 0; half < width / 128; ++half)
                for (int i = 0; i < 2; ++i)
                    sl(r, half * 2 + i, 64,
                       gl(a, half * 2 + ((gl(b, half * 2 + i, 64) >> 1) & 1),
                          64));
            evex_set_dest(c, r, 64);
        }
        return true;
    }
    if (op == 0x13) {  // vcvtph2ps
        int src_w = width / 2;
        Vec512 src = evex_src2(c, src_w);
        std::vector<double> vals;
        for (int i = 0; i < src_w / 16; ++i)
            vals.push_back((double)f16_to_f32((uint16_t)gl(src, i, 16)));
        evex_set_dest(c, fp_pack512(vals, width, false), 32);
        return true;
    }
    if (op == 0x18 || op == 0x19 || op == 0x1A || op == 0x1B ||
        op == 0x58 || op == 0x59 || op == 0x5A || op == 0x5B ||
        op == 0x78 || op == 0x79 || op == 0x7A || op == 0x7B ||
        op == 0x7C) {  // broadcasts
        Vec512 r;
        int lane;
        if (op == 0x18) {
            lane = 32;
            uint64_t v = gl(evex_src2(c, 32), 0, 32);
            for (int i = 0; i < width / 32; ++i) sl(r, i, 32, v);
        } else if (op == 0x19) {
            lane = 64;
            uint64_t v = evex_src2(c, 64).w[0];
            for (int i = 0; i < width / 64; ++i) sl(r, i, 64, v);
        } else if (op == 0x1A || op == 0x5A) {
            lane = 32;  // vbroadcastf/i32x4, f64x2/i64x2
            Vec512 v = evex_src2(c, 128);
            for (int base = 0; base < width / 8; base += 16)
                std::memcpy(reinterpret_cast<uint8_t*>(r.w) + base, v.w, 16);
        } else if (op == 0x1B || op == 0x5B) {
            // vbroadcastf/i32x8, f64x4/i64x4: m256 source, zmm dest
            if (c.is_reg || width != 512) return false;
            lane = 32;
            Vec512 v;
            read(c.rmv, reinterpret_cast<uint8_t*>(v.w), 32);
            std::memcpy(r.w, v.w, 32);
            std::memcpy(reinterpret_cast<uint8_t*>(r.w) + 32, v.w, 32);
        } else if (op == 0x7A || op == 0x7B || op == 0x7C) {
            // vpbroadcastb/w/d/q from a GPR (mod=3 only)
            if (!c.is_reg) return false;
            lane = op == 0x7A ? 8 : op == 0x7B ? 16 : (c.w ? 64 : 32);
            if ((op == 0x7A || op == 0x7B) && c.w) return false;
            uint64_t v = get_reg((int)c.rmv, lane == 64 ? 8 : 4, true) &
                         mask_bits(lane);
            for (int i = 0; i < width / lane; ++i) sl(r, i, lane, v);
        } else if (op == 0x58) {
            lane = 32;
            uint64_t v = c.is_reg ? get_reg((int)c.rmv, 4, true)
                                  : read_int(c.rmv, 4);
            for (int i = 0; i < width / 32; ++i) sl(r, i, 32, v);
        } else if (op == 0x59) {
            lane = 64;
            uint64_t v = c.is_reg ? get_reg((int)c.rmv, 8, true)
                                  : read_int(c.rmv, 8);
            for (int i = 0; i < width / 64; ++i) sl(r, i, 64, v);
        } else if (op == 0x78) {
            lane = 8;
            uint64_t v = c.is_reg ? get_reg((int)c.rmv, 4, true) & 0xFF
                                  : read_int(c.rmv, 1);
            for (int i = 0; i < width / 8; ++i) sl(r, i, 8, v);
        } else {
            lane = 16;
            uint64_t v = c.is_reg ? get_reg((int)c.rmv, 4, true) & 0xFFFF
                                  : read_int(c.rmv, 2);
            for (int i = 0; i < width / 16; ++i) sl(r, i, 16, v);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x1C || op == 0x1D || op == 0x1E) {  // vpabsb/w/d
        int lane = op == 0x1C ? 8 : op == 0x1D ? 16 : 32;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            int64_t v = gls(b, i, lane);
            int64_t out = v == -(1ll << (lane - 1)) ? (1ll << (lane - 1))
                                                    : v < 0 ? -v : v;
            sl(r, i, lane, (uint64_t)out & mask_bits(lane));
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if ((op >= 0x20 && op <= 0x25) || (op >= 0x30 && op <= 0x35)) {
        // vpmovsx*/vpmovzx* (down-converts are the F3 forms in pmov)
        bool sign = op < 0x30;
        int kind = op & 0x0F;
        if (kind > 5) return false;
        static const int kSrc[6] = {8, 8, 8, 16, 16, 32};
        static const int kDst[6] = {16, 32, 64, 32, 64, 64};
        int src_lane = kSrc[kind], dst_lane = kDst[kind];
        int count = width / dst_lane;
        int src_w = count * src_lane;
        Vec512 src = evex_src2(c, src_w), r;
        for (int i = 0; i < count; ++i) {
            uint64_t v = sign ? (uint64_t)gls(src, i, src_lane)
                              : gl(src, i, src_lane);
            sl(r, i, dst_lane, v & mask_bits(dst_lane));
        }
        evex_set_dest(c, r, dst_lane);
        return true;
    }
    if (op == 0x26 || op == 0x27) {  // vptestm b/w/d/q -> k
        int lane = op == 0x26 ? (c.w ? 16 : 8) : (c.w ? 64 : 32);
        uint64_t bits = 0;
        for (int i = 0; i < width / lane; ++i)
            if (gl(a, i, lane) & gl(b, i, lane)) bits |= 1ull << i;
        evex_set_dest_k(c, bits);
        return true;
    }
    if (op == 0x28) {  // vpmuldq
        Vec512 r;
        for (int i = 0; i < width / 64; ++i)
            sl(r, i, 64,
               (uint64_t)(gls(a, 2 * i, 32) * gls(b, 2 * i, 32)));
        evex_set_dest(c, r, 64);
        return true;
    }
    if (op == 0x29 || op == 0x37) return evex_packed_int(c);
    if (op == 0x2A) {  // vmovntdqa load
        evex_set_dest(c, b, c.w ? 64 : 32);
        return true;
    }
    if (op == 0x2B) {  // vpackusdw
        Vec512 r;
        int out_i = 0;
        for (int base = 0; base < width; base += 128)
            for (const Vec512* val : {&a, &b})
                for (int i = 0; i < 4; ++i)
                    sl(r, out_i++, 16,
                       (uint64_t)sat_lane(gls(*val, base / 32 + i, 32), 16,
                                          false));
        evex_set_dest(c, r, 16);
        return true;
    }
    if (op == 0x2C || op == 0x2D) {  // vscalefps/pd/ss/sd
        bool pd = c.w != 0;
        bool scalar = op == 0x2D;
        int er = c.er < 0 ? 0 : c.er;
        if (er) {
            Vec512 r;
            int lane = pd ? 64 : 32;
            for (int i = 0; i < width / lane; ++i) {
                uint64_t xb = gl(a, i, lane), yb = gl(b, i, lane);
                FpParts x = fp_parts(xb, pd), y = fp_parts(yb, pd);
                uint64_t bits;
                if (x.nan || y.nan) {
                    bits = pd ? 0x7FF8000000000000ull : 0x7FC00000ull;
                } else if (x.inf || x.mant == 0) {
                    bits = xb;
                } else if (y.inf) {
                    bits = y.sign
                               ? xb & (pd ? 0x8000000000000000ull
                                          : 0x80000000ull)
                               : (x.sign ? (pd ? 0xFFF0000000000000ull
                                               : 0xFF800000ull)
                                         : (pd ? 0x7FF0000000000000ull
                                               : 0x7F800000ull));
                } else {
                    double yv = pd ? f64_of(yb)
                                   : (double)f32_of((uint32_t)yb);
                    int64_t e = (int64_t)std::floor(yv);
                    bits = round_exact_bits(
                        x.sign, big_u128(x.mant),
                        x.exp + (int)std::max<int64_t>(
                                    -100000,
                                    std::min<int64_t>(100000, e)),
                        pd ? 11 : 8, pd ? 52 : 23, er, x.sign);
                }
                sl(r, i, lane, bits);
            }
            if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
            else evex_set_dest(c, r, lane);
            return true;
        }
        auto av = fp_unpack512(a, width, pd);
        auto bv = fp_unpack512(b, width, pd);
        std::vector<double> out;
        for (size_t i = 0; i < av.size(); ++i) {
            double x = av[i], y = bv[i];
            if (std::isnan(x) || std::isnan(y)) out.push_back(nan_pos());
            else if (std::isinf(x) || x == 0) out.push_back(x);
            else {
                double exp = std::isinf(y) ? y : std::floor(y);
                double r;
                if (exp > 100000) r = std::copysign(
                    std::numeric_limits<double>::infinity(), x);
                else if (exp < -100000) r = std::copysign(0.0, x);
                else r = std::ldexp(x, (int)exp);
                out.push_back(r);
            }
        }
        Vec512 result = fp_pack512(out, width, pd);
        if (scalar)
            evex_scalar_dest(c, gl(result, 0, pd ? 64 : 32), pd);
        else
            evex_set_dest(c, result, pd ? 64 : 32);
        return true;
    }
    if (op == 0x04 || op == 0x0B) {  // vpmaddubsw / vpmulhrsw
        if (c.w) return false;
        Vec512 r;
        if (op == 0x04) {
            for (int i = 0; i < width / 16; ++i) {
                int64_t v = (int64_t)gl(a, 2 * i, 8) *
                                gls(b, 2 * i, 8) +
                            (int64_t)gl(a, 2 * i + 1, 8) *
                                gls(b, 2 * i + 1, 8);
                sl(r, i, 16,
                   (uint64_t)clampi(v, -32768, 32767) & 0xFFFF);
            }
        } else {
            for (int i = 0; i < width / 16; ++i) {
                int64_t v = (gls(a, i, 16) * gls(b, i, 16) + 0x4000) >>
                            15;
                sl(r, i, 16, (uint64_t)v & 0xFFFF);
            }
        }
        evex_set_dest(c, r, 16);
        return true;
    }
    if (op >= 0x4C && op <= 0x4F) {
        // vrcp14 (4C/4D) / vrsqrt14 (4E/4F) ps/pd/ss/sd
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x4D || op == 0x4F;
        Vec512 src = evex_src2(c, scalar ? 128 : width), r;
        int src_w = scalar ? 128 : width;
        for (int i = 0; i < src_w / lane; ++i)
            sl(r, i, lane,
               rcp14_bits(gl(src, i, lane), pd, op >= 0x4E));
        if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
        else evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x45 || op == 0x46 || op == 0x47 || op == 0x10 ||
        op == 0x11 || op == 0x12 || op == 0x14 || op == 0x15) {
        // variable shifts: 45 srlv, 46 srav, 47 sllv (d/q by W);
        // 10 vpsrlvw, 11 vpsravw, 12 vpsllvw (W=1);
        // 14 vprorvd/q, 15 vprolvd/q
        Vec512 r;
        if (op == 0x14 || op == 0x15) {
            int lane = c.w ? 64 : 32;
            for (int i = 0; i < width / lane; ++i) {
                uint64_t v = gl(a, i, lane);
                int count = (int)(gl(b, i, lane) & (lane - 1));
                uint64_t out = v;
                if (count && op == 0x15)
                    out = ((v << count) |
                           (v >> ((lane - count) % lane))) &
                          mask_bits(lane);
                else if (count)
                    out = ((v >> count) |
                           (v << ((lane - count) % lane))) &
                          mask_bits(lane);
                sl(r, i, lane, out);
            }
            evex_set_dest(c, r, lane);
            return true;
        }
        if ((op == 0x10 || op == 0x11 || op == 0x12) && !c.w)
            return false;
        int lane = (op == 0x10 || op == 0x11 || op == 0x12)
                       ? 16
                       : (c.w ? 64 : 32);
        for (int i = 0; i < width / lane; ++i) {
            uint64_t count = gl(b, i, lane), out;
            if (op == 0x45 || op == 0x10)
                out = count >= (uint64_t)lane ? 0 : gl(a, i, lane) >> count;
            else if (op == 0x46 || op == 0x11)
                out = (uint64_t)(gls(a, i, lane) >>
                                 std::min<uint64_t>(count, lane - 1)) &
                      mask_bits(lane);
            else
                out = count >= (uint64_t)lane
                          ? 0
                          : (gl(a, i, lane) << count) & mask_bits(lane);
            sl(r, i, lane, out);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x16 || op == 0x36) {  // vpermps / vpermd
        Vec512 r;
        int n = width / 32;
        for (int i = 0; i < n; ++i)
            sl(r, i, 32, gl(b, gl(a, i, 32) & (n - 1), 32));
        evex_set_dest(c, r, 32);
        return true;
    }
    {
        int lane = 0;
        bool sign = false, ismax = false;
        switch (op) {
            case 0x38: lane = 8; sign = true; break;
            case 0x39: lane = 32; sign = true; break;
            case 0x3A: lane = 16; break;
            case 0x3B: lane = 32; break;
            case 0x3C: lane = 8; sign = true; ismax = true; break;
            case 0x3D: lane = 32; sign = true; ismax = true; break;
            case 0x3E: lane = 16; ismax = true; break;
            case 0x3F: lane = 32; ismax = true; break;
            default: break;
        }
        if (lane) {  // vpmin/max s/us b/w/d
            Vec512 r = lane_op(
                lane,
                [&](int64_t x, int64_t y) {
                    return ismax ? std::max(x, y) : std::min(x, y);
                },
                sign);
            evex_set_dest(c, r, lane);
            return true;
        }
    }
    if (op == 0x40) {  // vpmulld / vpmullq
        int lane = c.w ? 64 : 32;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i)
            sl(r, i, lane,
               (gl(a, i, lane) * gl(b, i, lane)) & mask_bits(lane));
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x42 || op == 0x43) {  // vgetexpps/pd/ss/sd
        bool pd = c.w != 0;
        bool scalar = op == 0x43;
        auto vals = fp_unpack512(scalar ? evex_src2(c, 128) : b,
                                 scalar ? 128 : width, pd);
        std::vector<double> out;
        for (double y : vals) {
            if (std::isnan(y)) out.push_back(nan_pos());
            else if (std::isinf(y))
                out.push_back(std::numeric_limits<double>::infinity());
            else if (y == 0)
                out.push_back(-std::numeric_limits<double>::infinity());
            else {
                int e;
                std::frexp(std::fabs(y), &e);
                out.push_back((double)(e - 1));
            }
        }
        Vec512 result = fp_pack512(out, scalar ? 128 : width, pd);
        if (scalar)
            evex_scalar_dest(c, gl(result, 0, pd ? 64 : 32), pd);
        else
            evex_set_dest(c, result, pd ? 64 : 32);
        return true;
    }
    if (op == 0x44) {  // vplzcntd/q
        int lane = c.w ? 64 : 32;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t v = gl(b, i, lane);
            // bit_length(v) = 64 - clzll(v); out = lane - bit_length
            int out = v ? lane - (64 - __builtin_clzll(v)) : lane;
            sl(r, i, lane, (uint64_t)out);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x55) {  // vpopcntd/q
        int lane = c.w ? 64 : 32;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i)
            sl(r, i, lane, (uint64_t)__builtin_popcountll(gl(b, i, lane)));
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x64 || op == 0x65 || op == 0x66) {
        // vblendmps/pd, vpblendmd/q: writemask is the blend mask
        int lane = c.w ? 64 : 32;
        uint64_t mask_bits_k = c.mask ? k[c.mask] : 0;
        Vec512 r;
        for (int i = 0; i < width / lane; ++i)
            sl(r, i, lane,
               (mask_bits_k >> i) & 1 ? gl(b, i, lane) : gl(a, i, lane));
        int saved = c.mask;
        c.mask = 0;
        evex_set_dest(c, r, lane);
        c.mask = saved;
        return true;
    }
    if (op == 0x75 || op == 0x76 || op == 0x77 || op == 0x7D || op == 0x7E ||
        op == 0x7F || op == 0x8D) {
        // two-source permutes: 75/7D b/w, 76/7E d/q, 77/7F ps/pd,
        // 8D vpermb/w (index in src1, table in src2)
        int lane;
        if (op == 0x75 || op == 0x7D || op == 0x8D) lane = c.w ? 16 : 8;
        else lane = c.w ? 64 : 32;
        int n = width / lane;
        Vec512 r;
        if (op == 0x8D) {
            for (int i = 0; i < n; ++i)
                sl(r, i, lane, gl(b, gl(a, i, lane) & (n - 1), lane));
        } else if (op == 0x7D || op == 0x7E || op == 0x7F) {
            // vpermt2: index in dest, tables src1 (low) + src2 (high)
            Vec512 idx = evex_dest_old(c);
            for (int i = 0; i < n; ++i) {
                int sel = (int)(gl(idx, i, lane) & (2 * n - 1));
                sl(r, i, lane,
                   sel < n ? gl(a, sel, lane) : gl(b, sel - n, lane));
            }
        } else {
            // vpermi2: index in src1, tables dest (low) + src2 (high)
            Vec512 dest = evex_dest_old(c);
            for (int i = 0; i < n; ++i) {
                int sel = (int)(gl(a, i, lane) & (2 * n - 1));
                sl(r, i, lane,
                   sel < n ? gl(dest, sel, lane) : gl(b, sel - n, lane));
            }
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    return false;
}

bool X86::evex_pmov(EvexCtx& c) {
    int width = c.width, op = c.op;
    if (op == 0x28 || op == 0x38) {  // vpmovm2b/w/d/q
        int lane = op == 0x28 ? (c.w ? 16 : 8) : (c.w ? 64 : 32);
        if (!c.is_reg) return false;
        uint64_t kbits = k[c.rmv & 7];
        Vec512 r;
        for (int i = 0; i < width / lane; ++i)
            sl(r, i, lane, (kbits >> i) & 1 ? mask_bits(lane) : 0);
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x29 || op == 0x39) {  // vpmovb/w/d/q2m
        int lane = op == 0x29 ? (c.w ? 16 : 8) : (c.w ? 64 : 32);
        Vec512 src = evex_src2(c);
        uint64_t bits = 0;
        for (int i = 0; i < width / lane; ++i)
            if ((gl(src, i, lane) >> (lane - 1)) & 1) bits |= 1ull << i;
        evex_set_dest_k(c, bits);
        return true;
    }
    // Down-converts: op&0x0F selects wb/db/qb/dw/qw/qd, the high
    // nibble the flavour (1 unsigned-saturating, 2 signed-
    // saturating, 3 truncating).  The ModRM reg field is the source
    // vector; rm is the destination (register or memory).
    static const int conv[6][2] = {{16, 8}, {32, 8}, {64, 8},
                                   {32, 16}, {64, 16}, {64, 32}};
    int src_lane = conv[op & 0x0F][0], dst_lane = conv[op & 0x0F][1];
    int count = width / src_lane;
    int out_w = count * dst_lane;
    Vec512 src = and512(zmm[c.ridx], mask512(width)), r;
    for (int i = 0; i < count; ++i) {
        int64_t v = gls(src, i, src_lane);
        if ((op >> 4) == 1)
            v = clampi(v, 0, (1ll << dst_lane) - 1);
        else if ((op >> 4) == 2)
            v = clampi(v, -(1ll << (dst_lane - 1)),
                       (1ll << (dst_lane - 1)) - 1);
        sl(r, i, dst_lane, (uint64_t)v & mask_bits(dst_lane));
    }
    if (c.is_reg) {
        if (c.mask) {
            Vec512 old = and512(zmm[c.rmv], mask512(out_w)), merged;
            for (int i = 0; i < count; ++i) {
                if ((k[c.mask] >> i) & 1)
                    sl(merged, i, dst_lane, gl(r, i, dst_lane));
                else if (!c.zeroing)
                    sl(merged, i, dst_lane, gl(old, i, dst_lane));
            }
            r = merged;
        }
        zmm[c.rmv] = and512(r, mask512(out_w));
    } else if (c.mask) {
        for (int i = 0; i < count; ++i)
            if ((k[c.mask] >> i) & 1)
                write_int(c.rmv + i * (dst_lane / 8), gl(r, i, dst_lane),
                          dst_lane / 8);
    } else {
        write(c.rmv, reinterpret_cast<const uint8_t*>(r.w), out_w / 8);
    }
    return true;
}

bool X86::evex_3a(EvexCtx& c) {
    int prefix = c.prefix, width = c.width, op = c.op;
    if ((op == 0x52 || op == 0x53) && prefix == 0x66) {
        // AVX10.2 vminmaxps/pd (52) and vminmaxss/sd (53);
        // executed, AVX10 stays unadvertised.
        int imm = fetch1();
        if (imm & 0xE0) return false;  // imm8[7:5] reserved
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        uint64_t sign_bit = pd ? 1ull << 63 : 1ull << 31;
        uint64_t inf_bits = pd ? 0x7FFull << 52 : 0xFFull << 23;
        uint64_t quiet = pd ? 1ull << 51 : 1ull << 22;
        bool scalar = op == 0x53;
        int src_w = scalar ? 128 : width;
        Vec512 av = evex_src1(c, src_w);
        Vec512 bv;
        if (scalar && !c.is_reg)
            sl(bv, 0, lane, read_int(c.rmv, lane / 8));
        else
            bv = evex_src2(c, src_w);
        if (scalar) {
            evex_scalar_dest(c, minmax_bits(gl(av, 0, lane),
                                            gl(bv, 0, lane),
                                            sign_bit, inf_bits,
                                            quiet, imm), pd);
        } else {
            Vec512 r;
            for (int i = 0; i < width / lane; ++i)
                sl(r, i, lane, minmax_bits(gl(av, i, lane),
                                           gl(bv, i, lane),
                                           sign_bit, inf_bits,
                                           quiet, imm));
            evex_set_dest(c, r, lane);
        }
        return true;
    }
    Vec512 a = evex_src1(c), b = evex_src2(c);
    if ((op == 0xCE || op == 0xCF) && prefix == 0x66 && c.w) {
        int imm = fetch1();  // vgf2p8affine(invb)qb, byte writemask
        Vec512 r;
        gfni_exec_bytes(op == 0xCE ? 1 : 2,
                        reinterpret_cast<const uint8_t*>(a.w),
                        reinterpret_cast<const uint8_t*>(b.w),
                        reinterpret_cast<uint8_t*>(r.w), width / 8, imm);
        evex_set_dest(c, r, 8);
        return true;
    }
    if (op >= 0x70 && op <= 0x73 && prefix == 0x66) {
        // vpshld/vpshrd w/d/q imm8 (VBMI2 funnel shifts; count is
        // taken modulo the lane width)
        int imm = fetch1();
        int lane = (op == 0x70 || op == 0x72) ? 16 : (c.w ? 64 : 32);
        if ((op == 0x70 || op == 0x72) && !c.w) return false;
        int cnt = imm & (lane - 1);
        Vec512 r;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t x = gl(a, i, lane), y = gl(b, i, lane), out = x;
            if (cnt) {
                if (op == 0x70 || op == 0x71)  // shld: src1 on top
                    out = (x << cnt) | (y >> ((lane - cnt) % lane));
                else                            // shrd: src1 below
                    out = (x >> cnt) | (y << ((lane - cnt) % lane));
            }
            sl(r, i, lane, out & mask_bits(lane));
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x00 || op == 0x01) && prefix == 0x66) {
        int imm = fetch1();  // vpermq/vpermpd imm8
        Vec512 r;
        for (int half = 0; half < width / 256; ++half)
            for (int i = 0; i < 4; ++i)
                sl(r, half * 4 + i, 64,
                   gl(b, half * 4 + ((imm >> (2 * i)) & 3), 64));
        evex_set_dest(c, r, 64);
        return true;
    }
    if (op == 0x03 && prefix == 0x66) {  // valignd/q imm8
        int imm = fetch1();
        int lane = c.w ? 64 : 32;
        int n = width / lane;
        Vec512 r;
        for (int i = 0; i < n; ++i) {
            int sel = imm + i;
            uint64_t v = sel < n ? gl(b, sel, lane)
                         : sel < 2 * n ? gl(a, sel - n, lane)
                                       : 0;
            sl(r, i, lane, v);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x04 || op == 0x05) && prefix == 0x66) {
        int imm = fetch1();  // vpermilps/pd imm8
        Vec512 r;
        if (op == 0x04) {
            for (int half = 0; half < width / 128; ++half)
                for (int i = 0; i < 4; ++i)
                    sl(r, half * 4 + i, 32,
                       gl(b, half * 4 + ((imm >> (2 * i)) & 3), 32));
            evex_set_dest(c, r, 32);
        } else {
            for (int half = 0; half < width / 128; ++half)
                for (int i = 0; i < 2; ++i)
                    sl(r, half * 2 + i, 64,
                       gl(b, half * 2 + ((imm >> (2 * i)) & 1), 64));
            evex_set_dest(c, r, 64);
        }
        return true;
    }
    if ((op == 0x06 || op == 0x23 || op == 0x43) && prefix == 0x66) {
        int imm = fetch1();  // vperm2f128-class / vshuff32x4 / vshufi32x4
        if (width < 256) return false;
        Vec512 r;
        if (width == 256) {
            // halves: a-lo, a-hi, b-lo, b-hi
            auto chunk = [&](int sel, int pos) {
                if (sel & 8) return;
                const Vec512& src = sel < 2 ? a : b;
                std::memcpy(reinterpret_cast<uint8_t*>(r.w) + pos * 16,
                            reinterpret_cast<const uint8_t*>(src.w) +
                                (sel & 1) * 16,
                            16);
            };
            chunk(imm & 0xF, 0);
            chunk((imm >> 4) & 0xF, 1);
        } else {
            int sel[4] = {imm & 3, (imm >> 2) & 3, (imm >> 4) & 3,
                          (imm >> 6) & 3};
            for (int i = 0; i < 4; ++i) {
                const Vec512& src = i < 2 ? a : b;
                std::memcpy(reinterpret_cast<uint8_t*>(r.w) + i * 16,
                            reinterpret_cast<const uint8_t*>(src.w) +
                                sel[i] * 16,
                            16);
            }
        }
        evex_set_dest(c, r, 32);
        return true;
    }
    if (op >= 0x08 && op <= 0x0B && prefix == 0x66) {
        int imm = fetch1();  // vrndscaleps/pd/ss/sd imm8
        bool pd = op == 0x09 || op == 0x0B;
        bool scalar = op == 0x0A || op == 0x0B;
        int mode = imm & 3;
        if (imm & 4) mode = 0;
        int frac_bits = (imm >> 4) & 0xF;
        auto vals = fp_unpack512(b, width, pd);
        std::vector<double> out;
        for (double x : vals) {
            if (std::isnan(x) || std::isinf(x)) {
                out.push_back(x);
                continue;
            }
            double scale = std::ldexp(1.0, frac_bits);
            double y = x * scale, r;
            if (mode == 0) r = std::nearbyint(y);
            else if (mode == 1) r = std::floor(y);
            else if (mode == 2) r = std::ceil(y);
            else r = std::trunc(y);
            r = r / scale;
            out.push_back(r == 0 ? std::copysign(r, x) : r);
        }
        Vec512 result = fp_pack512(out, width, pd);
        if (scalar)
            evex_scalar_dest(c, gl(result, 0, pd ? 64 : 32), pd);
        else
            evex_set_dest(c, result, pd ? 64 : 32);
        return true;
    }
    if (op == 0x0F && prefix == 0x66) {  // vpalignr imm8
        int imm = fetch1();
        Vec512 r;
        for (int base = 0; base < width / 8; base += 16) {
            uint8_t concat[32];
            std::memcpy(concat, reinterpret_cast<const uint8_t*>(b.w) + base,
                        16);
            std::memcpy(concat + 16,
                        reinterpret_cast<const uint8_t*>(a.w) + base, 16);
            uint8_t* dst = reinterpret_cast<uint8_t*>(r.w) + base;
            if (imm < 32) {
                int n = std::min(16, 32 - imm);
                std::memcpy(dst, concat + imm, n);
            }
        }
        evex_set_dest(c, r, 8);
        return true;
    }
    if ((op == 0x18 || op == 0x38 || op == 0x1A || op == 0x3A) &&
        prefix == 0x66) {
        // vinsertf32x4/i32x4/f64x2/i64x2 (18/38, xmm source) and
        // vinsertf32x8/i32x8/f64x4/i64x4 (1A/3A, ymm source,
        // zmm dest, imm8[0] selects the half)
        int imm = fetch1();
        Vec512 r = a;
        if (op == 0x1A || op == 0x3A) {
            if (width != 512) return false;
            Vec512 src256 = evex_src2(c, 256);
            std::memcpy(reinterpret_cast<uint8_t*>(r.w) +
                            (imm & 1) * 32,
                        src256.w, 32);
        } else {
            Vec512 src128 = evex_src2(c, 128);
            int pos = (imm & 3) % (width / 128);
            std::memcpy(reinterpret_cast<uint8_t*>(r.w) + pos * 16,
                        src128.w, 16);
        }
        evex_set_dest(c, r, 32);
        return true;
    }
    if ((op == 0x19 || op == 0x39 || op == 0x1B || op == 0x3B) &&
        prefix == 0x66) {
        // vextractf32x4/i32x4/f64x2/i64x2 (19/39) and
        // vextractf32x8/i32x8/f64x4/i64x4 (1B/3B, ymm dest)
        int imm = fetch1();
        Vec512 src = zmm[c.ridx];
        int chunk_w, pos;
        if (op == 0x1B || op == 0x3B) {
            if (width != 512) return false;
            chunk_w = 256;
            pos = imm & 1;
        } else {
            chunk_w = 128;
            pos = (imm & 3) % (width / 128);
        }
        Vec512 half;
        std::memcpy(half.w,
                    reinterpret_cast<const uint8_t*>(src.w) +
                        pos * (chunk_w / 8),
                    chunk_w / 8);
        int lane = c.w ? 64 : 32;
        if (c.is_reg) {
            if (c.mask) {
                Vec512 old = and512(zmm[c.rmv], mask512(chunk_w));
                Vec512 out;
                for (int i = 0; i < chunk_w / lane; ++i) {
                    if ((k[c.mask] >> i) & 1)
                        sl(out, i, lane, gl(half, i, lane));
                    else if (!c.zeroing)
                        sl(out, i, lane, gl(old, i, lane));
                }
                half = out;
            }
            zmm[c.rmv] = and512(half, mask512(chunk_w));
        } else if (c.mask) {
            for (int i = 0; i < chunk_w / lane; ++i)
                if ((k[c.mask] >> i) & 1)
                    write_int(c.rmv + i * (lane / 8), gl(half, i, lane),
                              lane / 8);
        } else {
            write(c.rmv, reinterpret_cast<const uint8_t*>(half.w),
                  chunk_w / 8);
        }
        return true;
    }
    if (op == 0x1D && prefix == 0x66) {  // vcvtps2ph imm8
        // ModRM reg is the source, rm the destination (like the
        // pmov down-converts); imm rounding modes other than the
        // MXCSR default are approximated by round-to-nearest-even.
        // Overflow saturates to inf here; Python struct.pack('<e')
        // raises OverflowError instead (documented divergence).
        fetch1();
        Vec512 src = and512(zmm[c.ridx], mask512(width)), r;
        for (int i = 0; i < width / 32; ++i)
            sl(r, i, 16, f32_to_f16(f32_of((uint32_t)gl(src, i, 32))));
        int out_w = width / 2;
        if (c.is_reg) {
            if (c.mask) {
                Vec512 old = and512(zmm[c.rmv], mask512(out_w)), merged;
                for (int i = 0; i < out_w / 16; ++i) {
                    if ((k[c.mask] >> i) & 1)
                        sl(merged, i, 16, gl(r, i, 16));
                    else if (!c.zeroing)
                        sl(merged, i, 16, gl(old, i, 16));
                }
                r = merged;
            }
            zmm[c.rmv] = and512(r, mask512(out_w));
        } else if (c.mask) {
            for (int i = 0; i < out_w / 16; ++i)
                if ((k[c.mask] >> i) & 1)
                    write_int(c.rmv + i * 2, gl(r, i, 16), 2);
        } else {
            write(c.rmv, reinterpret_cast<const uint8_t*>(r.w), out_w / 8);
        }
        return true;
    }
    if ((op == 0x1E || op == 0x1F || op == 0x3E || op == 0x3F) &&
        prefix == 0x66) {
        int imm = fetch1() & 7;  // vpcmp* imm8 -> k
        int lane = (op == 0x1E || op == 0x1F) ? (c.w ? 64 : 32)
                                              : (c.w ? 16 : 8);
        bool unsig = op == 0x1E || op == 0x3E;
        uint64_t bits = 0;
        for (int i = 0; i < width / lane; ++i) {
            bool r;
            if (unsig) {
                uint64_t x = gl(a, i, lane), y = gl(b, i, lane);
                r = imm == 0 ? x == y : imm == 1 ? x < y : imm == 2 ? x <= y
                    : imm == 3 ? false : imm == 4 ? x != y
                    : imm == 5 ? x >= y : imm == 6 ? x > y : true;
            } else {
                int64_t x = gls(a, i, lane), y = gls(b, i, lane);
                r = imm == 0 ? x == y : imm == 1 ? x < y : imm == 2 ? x <= y
                    : imm == 3 ? false : imm == 4 ? x != y
                    : imm == 5 ? x >= y : imm == 6 ? x > y : true;
            }
            if (r) bits |= 1ull << i;
        }
        evex_set_dest_k(c, bits);
        return true;
    }
    if (op == 0x25 && prefix == 0x66) {  // vpternlogd/q imm8
        int imm = fetch1();
        int lane = c.w ? 64 : 32;
        Vec512 dest = evex_dest_old(c), r;
        for (int i = 0; i < width / lane; ++i) {
            uint64_t x = gl(dest, i, lane), y = gl(a, i, lane),
                     z = gl(b, i, lane), out = 0;
            for (int bit = 0; bit < lane; ++bit) {
                int idx = (int)(((x >> bit) & 1) << 2 |
                                ((y >> bit) & 1) << 1 | ((z >> bit) & 1));
                if ((imm >> idx) & 1) out |= 1ull << bit;
            }
            sl(r, i, lane, out);
        }
        evex_set_dest(c, r, lane);
        return true;
    }
    if (op == 0x44 && prefix == 0x66) {  // vpclmulqdq imm8
        int imm = fetch1();
        Vec512 r;
        for (int base = 0; base < width / 8; base += 16) {
            uint64_t av[2], bv[2];
            std::memcpy(av, reinterpret_cast<const uint8_t*>(a.w) + base, 16);
            std::memcpy(bv, reinterpret_cast<const uint8_t*>(b.w) + base, 16);
            uint64_t lo, hi;
            clmul128((imm & 0x01) ? av[1] : av[0],
                     (imm & 0x10) ? bv[1] : bv[0], lo, hi);
            uint64_t rv[2] = {lo, hi};
            std::memcpy(reinterpret_cast<uint8_t*>(r.w) + base, rv, 16);
        }
        evex_set_dest(c, r, 64);
        return true;
    }
    if (op >= 0x14 && op <= 0x17 && prefix == 0x66) {
        int imm = fetch1();  // vpextrb/w/d/q, vextractps
        Vec512 src = zmm[c.ridx];
        uint64_t val;
        int size;
        if (op == 0x14) { val = gl(src, imm & 15, 8); size = 1; }
        else if (op == 0x15) { val = gl(src, imm & 7, 16); size = 2; }
        else if (op == 0x17) { val = gl(src, imm & 3, 32); size = 4; }
        else {
            size = c.w ? 8 : 4;
            val = gl(src, imm & (size == 8 ? 1 : 3), size * 8);
        }
        if (c.is_reg)
            set_reg((int)c.rmv, val, (op == 0x16 && c.w) ? 8 : 4, true);
        else
            write_int(c.rmv, val, size);
        return true;
    }
    if ((op == 0x20 || op == 0x22) && prefix == 0x66) {
        int imm = fetch1();  // vpinsrb/d/q imm8
        int size = op == 0x20 ? 1 : (c.w ? 8 : 4);
        uint64_t src = c.is_reg
                           ? get_reg((int)c.rmv, size < 8 ? 4 : 8, true)
                           : read_int(c.rmv, size);
        int count = 16 / size;
        Vec512 base = evex_src1(c, 128);
        sl(base, imm % count, size * 8, src & mask_bits(size * 8));
        zmm[c.ridx] = and512(base, mask512(128));
        return true;
    }
    if (op == 0x21 && prefix == 0x66) {  // vinsertps imm8
        int imm = fetch1();
        uint64_t dword = c.is_reg ? gl(zmm[c.rmv], (imm >> 6) & 3, 32)
                                  : read_int(c.rmv, 4);
        Vec512 base = evex_src1(c, 128);
        sl(base, (imm >> 4) & 3, 32, dword);
        for (int i = 0; i < 4; ++i)
            if ((imm >> i) & 1) sl(base, i, 32, 0);
        zmm[c.ridx] = and512(base, mask512(128));
        return true;
    }
    if ((op == 0x26 || op == 0x27) && prefix == 0x66) {
        int imm = fetch1();               // vgetmantps/pd/ss/sd
        if (imm & 0xF0) return false;     // imm8[7:4] must be 0
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x27;
        int src_w = scalar ? 128 : width;
        Vec512 src = evex_src2(c, src_w), r;
        for (int i = 0; i < src_w / lane; ++i)
            sl(r, i, lane, getmant_bits(gl(src, i, lane), pd, imm));
        if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
        else evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x50 || op == 0x51) && prefix == 0x66) {
        int imm = fetch1();               // vrangeps/pd/ss/sd
        if (imm & 0xF0) return false;
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x51;
        int src_w = scalar ? 128 : width;
        Vec512 av = evex_src1(c, src_w), bv = evex_src2(c, src_w), r;
        for (int i = 0; i < src_w / lane; ++i)
            sl(r, i, lane,
               range_bits(gl(av, i, lane), gl(bv, i, lane), pd, imm));
        if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
        else evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x56 || op == 0x57) && prefix == 0x66) {
        int imm = fetch1();               // vreduceps/pd/ss/sd
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x57;
        int src_w = scalar ? 128 : width;
        Vec512 src = evex_src2(c, src_w), r;
        for (int i = 0; i < src_w / lane; ++i)
            sl(r, i, lane, reduce_bits(gl(src, i, lane), pd, imm));
        if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
        else evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x54 || op == 0x55) && prefix == 0x66) {
        // vfixupimmps/pd/ss/sd: src1 lanes classified, matching
        // src2 dword is the 8-entry action table, action 0
        // preserves the dest lane; imm8 requests MXCSR flags.
        int imm = fetch1();
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x55;
        int src_w = scalar ? 128 : width;
        Vec512 vals = evex_src1(c, src_w), tables = evex_src2(c, src_w);
        Vec512 dest_old = evex_dest_old(c, src_w), r;
        for (int i = 0; i < src_w / lane; ++i) {
            uint64_t v = gl(vals, i, lane);
            int cls = fixup_class(v, pd);
            uint64_t table = gl(tables, i * (lane / 32), 32);
            int action = (int)((table >> (cls * 4)) & 0xF);
            sl(r, i, lane,
               fixup_action(action, v, gl(dest_old, i, lane), pd));
            if (!c.mask || ((k[c.mask] >> i) & 1)) {
                if (cls == 2) {
                    if (imm & 1) mxcsr |= 1 << 2;
                    if (imm & 2) mxcsr |= 1;
                } else if (cls == 3) {
                    if (imm & 4) mxcsr |= 1 << 2;
                    if (imm & 8) mxcsr |= 1;
                } else if (cls == 1 || cls == 4 || cls == 5 ||
                           cls == 6) {
                    int bit = cls == 1 ? 4 : cls == 4 ? 5
                              : cls == 6 ? 6 : 7;
                    if (imm & (1 << bit)) mxcsr |= 1;
                }
            }
        }
        if (scalar) evex_scalar_dest(c, gl(r, 0, lane), pd);
        else evex_set_dest(c, r, lane);
        return true;
    }
    if ((op == 0x66 || op == 0x67) && prefix == 0x66) {
        int imm = fetch1();               // vfpclassps/pd/ss/sd
        bool pd = c.w != 0;
        int lane = pd ? 64 : 32;
        bool scalar = op == 0x67;
        int src_w = scalar ? 128 : width;
        Vec512 src = evex_src2(c, src_w);
        uint64_t bits = 0;
        for (int i = 0; i < src_w / lane; ++i)
            if (imm & fp_class_mask(gl(src, i, lane), pd))
                bits |= 1ull << i;
        if (scalar) bits &= 1;
        evex_set_dest_k(c, bits);
        return true;
    }
    return false;
}

// ---- x87 (minimum-plus, values held as double like Python) ----
void X86::exec_x87(int op, int rex, bool rex_present, uint64_t seg_base,
                   bool addr32, uint64_t start) {
    Rm rm = decode_modrm((rex >> 2) & 1, (rex >> 1) & 1, rex & 1,
                         seg_base, addr32);
    int digit = rm.reg & 7;
    auto push_st = [&](double v) { st.insert(st.begin(), v); };
    auto pop_st = [&]() { double v = st.empty() ? NAN : st[0];
                          if (!st.empty()) st.erase(st.begin()); return v; };
    auto top = [&]() -> double& {
        if (st.empty()) st.push_back(NAN);
        return st[0];
    };
    if (rm.is_reg) {
        int i = (int)rm.where & 7;
        double sti = i < (int)st.size() ? st[i] : NAN;
        switch (op) {
            case 0xD8:  // fadd/fmul/fcom/fcomp/fsub/fsubr/fdiv/fdivr st,st(i)
                switch (digit) {
                    case 0: top() += sti; return;
                    case 1: top() *= sti; return;
                    case 2: case 3: {
                        double a = top();
                        fpu_sw = (fpu_sw & ~0x4500) |
                                 (std::isnan(a) || std::isnan(sti) ? 0x4500
                                  : a < sti ? 0x0100 : a == sti ? 0x4000 : 0);
                        if (digit == 3) pop_st();
                        return;
                    }
                    case 4: top() -= sti; return;
                    case 5: top() = sti - top(); return;
                    case 6: top() /= sti; return;
                    case 7: top() = sti / top(); return;
                }
                break;
            case 0xD9:
                if (digit == 0) { push_st(sti); return; }       // fld st(i)
                if (digit == 1) { std::swap(top(), st[i]); return; }  // fxch
                if (digit == 2 && i == 0) return;               // fnop
                if (digit == 4) {  // misc
                    switch (i) {
                        case 0: top() = -top(); return;         // fchs
                        case 1: top() = std::fabs(top()); return;
                        case 4: {  // ftst
                            double a = top();
                            fpu_sw = (fpu_sw & ~0x4500) |
                                     (std::isnan(a) ? 0x4500 : a < 0 ? 0x0100
                                      : a == 0 ? 0x4000 : 0);
                            return;
                        }
                        case 5: {  // fxam (approx)
                            fpu_sw &= ~0x4700;
                            return;
                        }
                    }
                }
                if (digit == 5) {  // constants
                    static const double kC[8] = {
                        1.0, 3.321928094887362, 1.4426950408889634,
                        3.141592653589793, 0.3010299956639812,
                        0.6931471805599453, 0.0, 0.0};
                    push_st(kC[i]);
                    return;
                }
                if (digit == 6) {  // f2xm1/fyl2x/fptan/fpatan/fxtract/fprem1/fdecstp/fincstp
                    switch (i) {
                        case 0: top() = std::pow(2.0, top()) - 1; return;
                        case 1: { double y = pop_st(); top() = top() * std::log2(y); return; }
                        case 2: push_st(1.0); top() = 1.0; st[1] = std::tan(st[1]); return;
                        case 3: { double x = pop_st(); top() = std::atan2(top(), x); return; }
                        case 4: { double v = top(); int e; double m = std::frexp(v, &e);
                                  top() = e - 1; push_st(m * 2); return; }
                        case 5: { double a = top(), b = st.size() > 1 ? st[1] : NAN;
                                  top() = std::remainder(a, b); return; }
                        case 6: return;  // fdecstp
                        case 7: return;  // fincstp
                    }
                }
                if (digit == 7) {  // fprem/fyl2xp1/fsqrt/fsincos/frndint/fscale/fsin/fcos
                    switch (i) {
                        case 0: { double b = st.size() > 1 ? st[1] : NAN;
                                  top() = std::fmod(top(), b); return; }
                        case 1: { double y = pop_st(); top() = top() * std::log2(y + 1); return; }
                        case 2: top() = std::sqrt(top()); return;
                        case 3: { double v = top(); top() = std::cos(v);
                                  push_st(std::sin(v)); return; }
                        case 4: top() = std::nearbyint(top()); return;
                        case 5: top() = std::ldexp(top(), (int)(st.size() > 1 ? st[1] : 0)); return;
                        case 6: top() = std::sin(top()); return;
                        case 7: top() = std::cos(top()); return;
                    }
                }
                break;
            case 0xDA:  // fcmovcc st, st(i)
                if (cond(digit * 2)) top() = sti;
                return;
            case 0xDB:
                if (digit <= 3) { if (cond(digit * 2 + 1)) top() = sti; return; }
                if (digit == 4) {  // fninit/fnclex etc (i selects)
                    if (i == 2) { st.clear(); fpu_cw = 0x037F; fpu_sw = 0; }
                    else if (i == 3) { st.clear(); }
                    return;
                }
                if (digit == 5) {  // fucomi
                    double a = top();
                    if (std::isnan(a) || std::isnan(sti)) zf = pf = cf = true;
                    else if (a > sti) zf = pf = cf = false;
                    else if (a < sti) { zf = pf = false; cf = true; }
                    else { zf = true; pf = cf = false; }
                    return;
                }
                if (digit == 6) {  // fcomi
                    double a = top();
                    if (std::isnan(a) || std::isnan(sti)) zf = pf = cf = true;
                    else if (a > sti) zf = pf = cf = false;
                    else if (a < sti) { zf = pf = false; cf = true; }
                    else { zf = true; pf = cf = false; }
                    return;
                }
                break;
            case 0xDC:  // fadd.. st(i), st
                if (i >= (int)st.size()) return;
                switch (digit) {
                    case 0: st[i] += top(); return;
                    case 1: st[i] *= top(); return;
                    case 4: st[i] -= top(); return;
                    case 5: st[i] = top() - st[i]; return;
                    case 6: st[i] /= top(); return;
                    case 7: st[i] = top() / st[i]; return;
                }
                break;
            case 0xDD:
                if (digit == 0) { if (i < (int)st.size()) st[i] = top(); return; }  // ffree->approx fst
                if (digit == 2) { if (i < (int)st.size()) st[i] = top(); return; }
                if (digit == 3) { if (i < (int)st.size()) st[i] = top(); pop_st(); return; }
                if (digit == 4) {  // fucom st(i)
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (std::isnan(a) || std::isnan(sti) ? 0x4500
                              : a < sti ? 0x0100 : a == sti ? 0x4000 : 0);
                    return;
                }
                if (digit == 5) {  // fucomp
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (std::isnan(a) || std::isnan(sti) ? 0x4500
                              : a < sti ? 0x0100 : a == sti ? 0x4000 : 0);
                    pop_st();
                    return;
                }
                break;
            case 0xDE:  // faddp.. / fcompp
                if (digit == 3 && i == 1) { pop_st(); pop_st(); return; }
                if (i >= (int)st.size()) return;
                switch (digit) {
                    case 0: st[i] += top(); break;
                    case 1: st[i] *= top(); break;
                    case 4: st[i] -= top(); break;
                    case 5: st[i] = top() - st[i]; break;
                    case 6: st[i] /= top(); break;
                    case 7: st[i] = top() / st[i]; break;
                    default: throw UnsupportedOpcode(op, start, "x87 DE");
                }
                pop_st();
                return;
            case 0xDF:
                if (digit == 4 && i == 0) {  // fnstsw ax
                    set_reg(0, fpu_sw, 2, false);
                    return;
                }
                if (digit == 5) {  // fucomip
                    double a = top();
                    if (std::isnan(a) || std::isnan(sti)) zf = pf = cf = true;
                    else if (a > sti) zf = pf = cf = false;
                    else if (a < sti) { zf = pf = false; cf = true; }
                    else { zf = true; pf = cf = false; }
                    pop_st();
                    return;
                }
                if (digit == 6) {  // fcomip
                    double a = top();
                    if (std::isnan(a) || std::isnan(sti)) zf = pf = cf = true;
                    else if (a > sti) zf = pf = cf = false;
                    else if (a < sti) { zf = pf = false; cf = true; }
                    else { zf = true; pf = cf = false; }
                    pop_st();
                    return;
                }
                break;
        }
        throw UnsupportedOpcode(op, start, "x87 reg");
    }
    // memory forms
    uint64_t addr = rm.where;
    auto mem_f32 = [&]() { return (double)f32_of((uint32_t)read_int(addr, 4)); };
    auto mem_f64 = [&]() { return f64_of(read_int(addr, 8)); };
    auto mem_f80 = [&]() {
        uint64_t mant = read_int(addr, 8);
        int exp = (int)read_int(addr + 8, 2);
        int sign = exp >> 15;
        exp &= 0x7FFF;
        double v;
        if (exp == 0x7FFF) v = mant == (1ull << 63) ? INFINITY : NAN;
        else if (exp == 0) v = std::ldexp((double)mant, -16445);
        else v = std::ldexp((double)mant, exp - 16383 - 63);
        return sign ? -v : v;
    };
    auto store_f80 = [&](double v) {
        int sign = std::signbit(v) ? 1 : 0;
        uint64_t mant;
        int exp;
        if (std::isnan(v)) { mant = 0xC000000000000000ull; exp = 0x7FFF; }
        else if (std::isinf(v)) { mant = 1ull << 63; exp = 0x7FFF; }
        else if (v == 0) { mant = 0; exp = 0; }
        else {
            int e;
            double m = std::frexp(std::fabs(v), &e);  // [0.5,1)
            mant = (uint64_t)std::ldexp(m, 64);
            exp = e - 1 + 16383;
        }
        write_int(addr, mant, 8);
        write_int(addr + 8, (sign << 15) | exp, 2);
    };
    switch (op) {
        case 0xD8: {  // fadd/fmul/fcom/fcomp/fsub/fsubr/fdiv/fdivr m32
            double y = mem_f32();
            switch (digit) {
                case 0: top() += y; return;
                case 1: top() *= y; return;
                case 2: case 3: {
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (std::isnan(a) || std::isnan(y) ? 0x4500
                              : a < y ? 0x0100 : a == y ? 0x4000 : 0);
                    if (digit == 3) pop_st();
                    return;
                }
                case 4: top() -= y; return;
                case 5: top() = y - top(); return;
                case 6: top() /= y; return;
                case 7: top() = y / top(); return;
            }
            break;
        }
        case 0xD9:
            switch (digit) {
                case 0: push_st(mem_f32()); return;
                case 2: write_int(addr, bits_of((float)top()), 4); return;
                case 3: write_int(addr, bits_of((float)pop_st()), 4); return;
                case 4: return;  // fldenv (ignore)
                case 5: fpu_cw = (uint16_t)read_int(addr, 2); return;  // fldcw
                case 6: return;  // fnstenv
                case 7: write_int(addr, fpu_cw, 2); return;  // fnstcw
            }
            break;
        case 0xDA: {  // fiadd.. m32 int
            double y = (double)(int32_t)read_int(addr, 4);
            switch (digit) {
                case 0: top() += y; return;
                case 1: top() *= y; return;
                case 2: case 3: {
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (std::isnan(a) ? 0x4500 : a < y ? 0x0100
                              : a == y ? 0x4000 : 0);
                    if (digit == 3) pop_st();
                    return;
                }
                case 4: top() -= y; return;
                case 5: top() = y - top(); return;
                case 6: top() /= y; return;
                case 7: top() = y / top(); return;
            }
            break;
        }
        case 0xDB:
            switch (digit) {
                case 0: push_st((double)(int32_t)read_int(addr, 4)); return;
                case 1: write_int(addr, (uint32_t)(int32_t)std::trunc(top()), 4); return;
                case 2: write_int(addr, (uint32_t)(int32_t)std::nearbyint(top()), 4); return;
                case 3: write_int(addr, (uint32_t)(int32_t)std::nearbyint(pop_st()), 4); return;
                case 5: push_st(mem_f80()); return;
                case 7: store_f80(pop_st()); return;
            }
            break;
        case 0xDC: {  // fadd.. m64
            double y = mem_f64();
            switch (digit) {
                case 0: top() += y; return;
                case 1: top() *= y; return;
                case 2: case 3: {
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (std::isnan(a) || std::isnan(y) ? 0x4500
                              : a < y ? 0x0100 : a == y ? 0x4000 : 0);
                    if (digit == 3) pop_st();
                    return;
                }
                case 4: top() -= y; return;
                case 5: top() = y - top(); return;
                case 6: top() /= y; return;
                case 7: top() = y / top(); return;
            }
            break;
        }
        case 0xDD:
            switch (digit) {
                case 0: push_st(mem_f64()); return;
                case 1: write_int(addr, (uint64_t)(int64_t)std::trunc(top()), 8); return;
                case 2: write_int(addr, bits_of(top()), 8); return;
                case 3: write_int(addr, bits_of(pop_st()), 8); return;
                case 4: return;  // frstor
                case 6: return;  // fnsave
                case 7: write_int(addr, fpu_sw, 2); return;  // fnstsw
            }
            break;
        case 0xDE: {  // fiadd.. m16
            double y = (double)(int16_t)read_int(addr, 2);
            switch (digit) {
                case 0: top() += y; return;
                case 1: top() *= y; return;
                case 2: case 3: {
                    double a = top();
                    fpu_sw = (fpu_sw & ~0x4500) |
                             (a < y ? 0x0100 : a == y ? 0x4000 : 0);
                    if (digit == 3) pop_st();
                    return;
                }
                case 4: top() -= y; return;
                case 5: top() = y - top(); return;
                case 6: top() /= y; return;
                case 7: top() = y / top(); return;
            }
            break;
        }
        case 0xDF:
            switch (digit) {
                case 0: push_st((double)(int16_t)read_int(addr, 2)); return;
                case 1: write_int(addr, (uint16_t)(int16_t)std::trunc(top()), 2); return;
                case 2: write_int(addr, (uint16_t)(int16_t)std::nearbyint(top()), 2); return;
                case 3: write_int(addr, (uint16_t)(int16_t)std::nearbyint(pop_st()), 2); return;
                case 4: push_st(mem_f80()); return;  // fbld approx
                case 5: push_st((double)(int64_t)read_int(addr, 8)); return;
                case 6: store_f80(pop_st()); return;  // fbstp approx
                case 7: write_int(addr, (uint64_t)(int64_t)std::nearbyint(pop_st()), 8); return;
            }
            break;
    }
    (void)rex_present;
    throw UnsupportedOpcode(op, start, "x87 mem");
}

}  // namespace hostemu
