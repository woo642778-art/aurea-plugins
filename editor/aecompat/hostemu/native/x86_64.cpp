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
        throw GuestMemoryError(va);
    return it->second;
}
X86::Page& X86::page_mut(uint64_t va, uint8_t perm) {
    auto it = pages_.find(va & ~(kPage - 1));
    if (it == pages_.end() || (perm && !(it->second.perms & perm)))
        throw GuestMemoryError(va);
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
                          uint64_t seg_base, bool addr32) {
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
        addr = rip + disp;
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
    auto decode = [&]() { return decode_modrm(r_bit, x_bit, b_bit, seg_base, addr32); };

    if ((op == 0xC4 || op == 0xC5) && !rex_present && !op66 && !rep) {
        exec_vex(op, start, seg_base, addr32);
        return;
    }
    if (op == 0x62) throw UnsupportedOpcode(op, start, "EVEX/AVX-512");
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
    if (op == 0xE8) { int64_t rel = (int64_t)fetch_int(4, true); push(rip); rip += rel; return; }
    if (op == 0xC2 || op == 0xC3) {
        uint64_t imm = op == 0xC2 ? fetch_int(2) : 0;
        rip = pop();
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
            push(rip); rip = target;
        } else if (op == 0xFF && digit == 4) {
            rip = rm_get(rm, 8, rex_present);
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
// ---- 0F escape: integer ops + SSE dispatch ----
void X86::exec_0f(int op2, int prefix, bool op66, int rex, bool rex_present,
                  uint64_t seg_base, bool addr32, uint64_t start) {
    int r_bit = (rex >> 2) & 1, x_bit = (rex >> 1) & 1, b_bit = rex & 1;
    int opsize = (rex & 8) ? 8 : (op66 ? 2 : 4);
    auto decode = [&]() { return decode_modrm(r_bit, x_bit, b_bit, seg_base, addr32); };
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
    if (op2 == 0xC7) {  // cmpxchg8b/16b, rdrand/rdseed
        Rm rm = decode();
        int digit = rm.reg & 7;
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
    if (op2 == 0xA2) {  // cpuid stub (identical to Python)
        uint64_t leaf = reg[0] & 0xFFFFFFFFull;
        if (leaf == 0) { reg[0]=7; reg[3]=0x756E6547; reg[2]=0x49656E69; reg[1]=0x6C65746E; }
        else if (leaf == 1) {
            reg[0]=0x000906E9; reg[3]=0x00020800;
            reg[1]=(1ull<<0)|(1ull<<9)|(1ull<<19)|(1ull<<20)|(1ull<<23)|(1ull<<27)|(1ull<<28);
            reg[2]=(1ull<<0)|(1ull<<4)|(1ull<<5)|(1ull<<6)|(1ull<<8)|(1ull<<9)|(1ull<<11)|(1ull<<15)|(1ull<<23)|(1ull<<24)|(1ull<<25)|(1ull<<26)|(1ull<<28);
        } else if (leaf == 7) { reg[0]=0; reg[3]=(1ull<<5)|(1ull<<9); reg[1]=0; reg[2]=0; }
        else if (leaf == 0x80000000ull) { reg[0]=0x80000001ull; reg[3]=reg[1]=reg[2]=0; }
        else if (leaf == 0x80000001ull) { reg[0]=reg[3]=reg[1]=0; reg[2]=(1ull<<29)|(1ull<<27); }
        else reg[0]=reg[3]=reg[1]=reg[2]=0;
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
    if (op2 == 0x06 || op2 == 0x08 || op2 == 0x09 || op2 == 0x30 || op2 == 0x37) return;
    if (op2 == 0x32 || op2 == 0x33) { reg[0] = reg[2] = 0; return; }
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
        if (rm.is_reg) {
            if (digit == 2 && rm.where == 0) { reg[0] = 0x7; reg[2] = 0; }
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
        if (op2 == 0x1E && prefix == 0xF3 && rm.is_reg && (rm.reg & 7) == 1)
            reg[rm.where] = 0;
        return;
    }
    if (op2 == 0xAE) {
        Rm rm = decode();
        int digit = rm.reg & 7;
        if (rm.is_reg) {
            if (prefix == 0xF3 && digit <= 3) {
                if (digit == 0) reg[rm.where] = fs_base;
                else if (digit == 1) fs_base = reg[rm.where];
                else if (digit == 2) reg[rm.where] = gs_base;
                else gs_base = reg[rm.where];
            }
            return;
        }
        if (digit == 0 || digit == 4) {  // fxsave/xsave xmm area
            std::vector<uint8_t> area(512, 0);
            std::memcpy(area.data(), &fpu_cw, 2);
            std::memcpy(area.data() + 2, &fpu_sw, 2);
            std::memcpy(area.data() + 24, &mxcsr, 4);
            for (int i = 0; i < 16; ++i)
                std::memcpy(area.data() + 160 + i * 16, ymm[i].w, 16);
            write(rm.where, area.data(), 512);
        } else if (digit == 1 || digit == 5) {
            auto area = read(rm.where, 512);
            std::memcpy(&fpu_cw, area.data(), 2);
            std::memcpy(&fpu_sw, area.data() + 2, 2);
            std::memcpy(&mxcsr, area.data() + 24, 4);
            for (int i = 0; i < 16; ++i) {
                ymm[i] = Vec256{};
                std::memcpy(ymm[i].w, area.data() + 160 + i * 16, 16);
            }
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
            for (auto& y : ymm) {
                if (L) y = Vec256{};
                else { y.w[2] = 0; y.w[3] = 0; }
            }
        }
        return true;
    }
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1, b_bit = c.rex & 1;
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32);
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
        } else if (prefix == 0x66 || prefix == 0xF3) {  // movq xmm, r/m64 (Python semantics)
            Vec256 r;
            r.w[0] = rm.is_reg ? ymm[rm.where].w[0] : read_int(rm.where, 8);
            vec_set_dest(dst, r, vex, false);
        } else {  // movd r/m32, xmm
            rm_set(rm, ymm[dst].w[0] & 0xFFFFFFFFull, 4, c.rex_present);
        }
        return true;
    }
    if (op == 0xE6) {  // cvtpd2dq(66)/cvttpd2dq(F2)/cvtpd2pi?/movq2dq(F3)
        Vec256 src = B(), out;
        if (prefix == 0x66 || prefix == 0xF2) {
            int n = width / 8;
            for (int i = 0; i < n; ++i) {
                double y = ld(src, i);
                int32_t v = std::isnan(y) ? INT32_MIN
                    : (int32_t)(prefix == 0xF2 ? std::trunc(y) : std::nearbyint(y));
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
    if (c.prefix != 0x66 && !(vex && op >= 0xDB)) {
        // most 0F38 ops require 66; VEX pp encodes it in prefix already
        if (c.prefix != 0x66) return false;
    }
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
        case 0x14: case 0x15: {  // blendvps/blendvpd (mask xmm0 / VEX: implicit? legacy xmm0)
            Vec256 maskv = ymm[0];
            if (op == 0x14) {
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
        case 0xDB: case 0xDC: case 0xDD: case 0xDE: case 0xDF: {
            // AES-NI: not implemented (Python: unsupported too)
            return false;
        }
        default: return false;
    }
    setD(r);
    return true;
}

bool X86::exec_sse_0f3a(int op, const VecCtx& c) {
    bool vex = c.vex, L = c.L;
    int width = L ? 32 : 16;
    int r_bit = (c.rex >> 2) & 1, x_bit = (c.rex >> 1) & 1, b_bit = c.rex & 1;
    Rm rm = decode_modrm(r_bit, x_bit, b_bit, c.seg_base, c.addr32);
    int dst = rm.reg, src1 = vex ? c.vvvv : dst;
    auto A = [&]() { return vec_src(Rm{0, true, (uint64_t)src1}, width); };
    auto B = [&](int bytes = -1) { return vec_src(rm, bytes < 0 ? width : bytes); };
    auto setD = [&](const Vec256& v) { vec_set_dest(dst, v, vex, L); };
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
        default: return false;
    }
    setD(r);
    return true;
}

// ---- VEX decode ----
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
    // AVX2 / VEX-only ops not in the 0F SSE table
    if (c.map == 2 && (op == 0x18 || op == 0x19 || op == 0x1A || op == 0x1B ||
                       op == 0x1C || op == 0x1D || op == 0x1E)) {
        // vbroadcastss/sd/f128, vinsertf128/vextractf128 handled below
    }
    bool ok = false;
    if (c.map == 1) ok = exec_sse(op, c);
    else if (c.map == 2) ok = vex_0f38(op, c);
    else if (c.map == 3) ok = vex_0f3a(op, c);
    if (!ok) throw UnsupportedOpcode(op, start, "VEX");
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
                            c.seg_base, c.addr32);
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
