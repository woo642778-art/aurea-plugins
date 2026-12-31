// pe_pf.cpp -- see pe_pf.h.
#include "pe_pf.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <set>

namespace hostemu {
namespace {
constexpr uint64_t kHeapBase = 0x00007F0000000000ull;
constexpr uint64_t kTrampBase = 0x00007F1000000000ull;
constexpr uint64_t kStackBase = 0x00007F2000000000ull;
constexpr uint64_t kStackSize = 0x1000000;
constexpr uint64_t kHaltAddr = 0x00007F3000000000ull;
constexpr uint64_t kTebAddr = 0x00007F4000000000ull;
int32_t s32(uint64_t v) { return (int32_t)(v & 0xFFFFFFFFull); }
double f64bits(uint64_t b) { double d; std::memcpy(&d, &b, 8); return d; }
uint64_t bits64(double d) { uint64_t b; std::memcpy(&b, &d, 8); return b; }
float f32bits(uint32_t b) { float f; std::memcpy(&f, &b, 4); return f; }
uint32_t bits32(float f) { uint32_t b; std::memcpy(&b, &f, 4); return b; }
}  // namespace

PeRuntime::PeRuntime() : heap_next_(kHeapBase), tramp_next_(kTrampBase) {
    setup_teb();
    build_stubs();
}
void PeRuntime::setup_teb() {
    cpu.map_region(kTebAddr, 0x2000, "rw");
    tls_slots_ = kTebAddr + 0x1000;
    cpu.write_raw_int(kTebAddr + 0x08, kStackBase + kStackSize, 8);
    cpu.write_raw_int(kTebAddr + 0x10, kStackBase, 8);
    cpu.write_raw_int(kTebAddr + 0x30, kTebAddr, 8);
    cpu.write_raw_int(kTebAddr + 0x58, tls_slots_, 8);
    cpu.fs_base = cpu.gs_base = kTebAddr;
    cpu.map_region(kStackBase, kStackSize, "rw");
    uint8_t ret = 0xC3;
    cpu.map_region(kHaltAddr, &ret, 1, "rx");
    cpu.map_region(kHaltAddr, 0x10, "rx");
}
uint64_t PeRuntime::alloc(uint64_t size, uint64_t align) {
    size = std::max<uint64_t>(size, 1);
    uint64_t rounded = (size + 15) / 16 * 16;
    auto it = free_list_.find(rounded);
    uint64_t addr;
    if (it != free_list_.end() && !it->second.empty()) {
        addr = it->second.back();
        it->second.pop_back();
        std::vector<uint8_t> zeros(rounded, 0);
        cpu.write(addr, zeros.data(), rounded);
    } else {
        addr = (heap_next_ + align - 1) / align * align;
        heap_next_ = addr + rounded;
        cpu.map_region(addr, rounded, "rw");
    }
    alloc_sizes_[addr] = rounded;
    return addr;
}
void PeRuntime::free_mem(uint64_t addr) {
    if (!addr) return;
    auto it = alloc_sizes_.find(addr);
    if (it != alloc_sizes_.end()) {
        free_list_[it->second].push_back(addr);
        alloc_sizes_.erase(it);
    }
}
uint64_t PeRuntime::alloc_bytes(const uint8_t* data, size_t size) {
    uint64_t a = alloc(size);
    if (size) cpu.write(a, data, size);
    return a;
}
uint64_t PeRuntime::alloc_cstr(const std::string& s) {
    uint64_t a = alloc(s.size() + 1);
    cpu.write(a, (const uint8_t*)s.c_str(), s.size() + 1);
    return a;
}
uint64_t PeRuntime::register_host(const std::string& name, X86::HostFn fn) {
    auto it = tramp_cache_.find(name);
    if (it != tramp_cache_.end()) {
        // Re-registration replaces the implementation at the same
        // trampoline address (mirrors pe_runtime.register_host;
        // register_import after load depends on this -- first-wins
        // would silently keep the missing-import stub, and smart
        // render callbacks re-registered per frame would keep the
        // first frame's captured buffers).
        cpu.register_host(it->second, std::move(fn));
        return it->second;
    }
    uint64_t addr = tramp_next_;
    tramp_next_ += 0x10;
    cpu.map_region(addr, 0x10, "rx");
    uint8_t ret = 0xC3;
    cpu.write_raw(addr, &ret, 1);
    cpu.register_host(addr, std::move(fn));
    tramp_cache_[name] = addr;
    return addr;
}
void PeRuntime::register_import(const std::string& name, X86::HostFn fn) {
    // Mirrors pe_runtime.PERuntime.register_import: this is how
    // an emulated device intercepts guest kernel registration
    // without the runtime knowing about GPUs.  GetProcAddress
    // lookups also see the new stub through stubs_.
    stubs_[name] = std::move(fn);
    if (!loaded_) return;
    std::string suffix = "!" + name;
    missing_imports.erase(
        std::remove_if(missing_imports.begin(), missing_imports.end(),
                       [&](const std::string& m) {
                           return m.size() >= suffix.size() &&
                                  m.compare(m.size() - suffix.size(),
                                            suffix.size(), suffix) == 0;
                       }),
        missing_imports.end());
    for (const auto& slot : import_slots_) {
        if (slot.name != name) continue;
        uint64_t stub = import_stub(slot.dll, slot.name, slot.ordinal);
        cpu.write_raw_int(slot.iat_addr, stub, 8);
    }
}
uint64_t PeRuntime::host_trampoline(const std::string& name) {
    auto it = stubs_.find(name);
    if (it == stubs_.end() && !name.empty() && name[0] == '_')
        it = stubs_.find(name.substr(1));
    if (it == stubs_.end()) return 0;
    return register_host(name, it->second);
}
std::string PeRuntime::cstr(uint64_t addr, size_t limit) const {
    if (!addr) return "";
    return cpu.read_cstr(addr, limit);
}
std::string PeRuntime::wcstr(uint64_t addr, size_t limit) const {
    std::string out;
    if (!addr) return out;
    for (size_t i = 0; i < limit; ++i) {
        uint16_t ch = (uint16_t)cpu.read_raw_int(addr + 2 * i, 2);
        if (!ch) break;
        if (ch < 0x80) out += (char)ch;
        else if (ch < 0x800) {
            out += (char)(0xC0 | (ch >> 6));
            out += (char)(0x80 | (ch & 0x3F));
        } else {
            out += (char)(0xE0 | (ch >> 12));
            out += (char)(0x80 | ((ch >> 6) & 0x3F));
            out += (char)(0x80 | (ch & 0x3F));
        }
    }
    return out;
}
uint64_t PeRuntime::call_guest(uint64_t addr,
                               const std::vector<uint64_t>& args,
                               uint64_t max_steps) {
    // Mirrors pe_runtime.PERuntime.call_guest, including the SEH /
    // C++ exception dispatch loop: a guest exception raised in this
    // segment is searched/unwound here; when no handler in this
    // segment handles it the signal propagates to the caller level,
    // which continues with its own segment.
    uint64_t saved_regs[16];
    std::memcpy(saved_regs, cpu.reg, sizeof(saved_regs));
    Vec256 saved_ymm[16];
    std::memcpy(saved_ymm, cpu.ymm, sizeof(saved_ymm));
    Vec512 saved_zmm[32];
    std::memcpy(saved_zmm, cpu.zmm, sizeof(saved_zmm));
    uint64_t saved_k[8];
    std::memcpy(saved_k, cpu.k, sizeof(saved_k));
    uint64_t saved_rip = cpu.rip;
    bool zf = cpu.zf, sf = cpu.sf, cf = cpu.cf, of = cpu.of;
    depth_++;
    int level = depth_;
    // continuation context for exception dispatch: if this call was
    // made from a host trampoline, the guest caller frame is at
    // [saved rsp]; top-level calls have no guest caller
    std::optional<seh::Context> continuation;
    if (saved_rip >= kTrampBase && saved_regs[4]) {
        try {
            uint64_t ret = cpu.read_int(saved_regs[4], 8);
            seh::Context ctx;
            std::memcpy(ctx.regs, saved_regs, sizeof(ctx.regs));
            ctx.rip = ret;
            ctx.rsp = saved_regs[4] + 8;
            for (int i = 0; i < 16; ++i) {
                ctx.xmm[i][0] = saved_ymm[i].w[0];
                ctx.xmm[i][1] = saved_ymm[i].w[1];
            }
            continuation = ctx;
        } catch (...) {
            continuation = std::nullopt;
        }
    }
    uint64_t result = 0;
    try {
        uint64_t stack_top = kStackBase + kStackSize - depth_ * 0x200000ull;
        uint64_t rsp = (stack_top - 0x1000) & ~0xFull;
        static const int kArgReg[4] = {1, 2, 8, 9};
        for (size_t i = 0; i < args.size(); ++i) {
            if (i >= 4)
                cpu.write_raw_int(rsp + 32 + 8 * (i - 4), args[i], 8);
            else
                cpu.reg[kArgReg[i]] = args[i];
        }
        rsp -= 8;
        cpu.write_raw_int(rsp, kHaltAddr, 8);
        cpu.reg[4] = rsp;
        cpu.rip = addr;
        while (true) {
            std::optional<seh::GuestExceptionSignal> signal;
            try {
                cpu.run_until(kHaltAddr, max_steps);
                result = cpu.reg[0];
                break;
            } catch (const Trap& exc) {
                signal = trap_signal(exc);
            } catch (const GuestMemoryError& exc) {
                signal = trap_signal(exc);
            } catch (seh::GuestExceptionSignal& exc) {
                signal = std::move(exc);
            } catch (seh::ExecuteHandlerSignal& target) {
                // RtlUnwindEx / direct language-handler call
                if (apply_execute_target(target, level)) continue;
                throw;
            } catch (seh::ContinueExecutionSignal& cont) {
                if (cont.level == level) {
                    std::memcpy(cpu.reg, cont.regs, sizeof(cpu.reg));
                    cpu.rip = cont.rip;
                    continue;
                }
                throw;
            }
            if (signal->target) {
                seh::DispatchResult res;
                res.kind = seh::DispatchResult::Execute;
                res.target = std::move(*signal->target);
                if (resume(res, level)) continue;
                throw *signal;
            }
            seh::DispatchResult res;
            try {
                res = dispatch(*signal, level, continuation);
            } catch (seh::ExecuteHandlerSignal& target) {
                // e.g. rethrow from a catch funclet whose handler
                // frame belongs to this level
                if (apply_execute_target(target, level)) continue;
                throw;
            }
            if (res.kind == seh::DispatchResult::None) {
                if (!continuation) {
                    // vectored continue handlers, then the
                    // unhandled-exception filter, get their say
                    // before the exception is reported unhandled
                    seh::DispatchResult resumed =
                        dispatcher.run_vectored_handlers(
                            *signal, level, true);
                    if (resumed.kind == seh::DispatchResult::None)
                        resumed = run_unhandled_filter(*signal, level);
                    if (resumed.kind != seh::DispatchResult::None &&
                        resume(resumed, level))
                        continue;
                    throw seh::UnhandledGuestException(
                        std::move(*signal));
                }
                throw *signal;  // outer level continues dispatch
            }
            if (resume(res, level)) continue;
            if (res.kind == seh::DispatchResult::Execute)
                throw res.target;
            seh::ContinueExecutionSignal cont;
            std::memcpy(cont.regs, res.regs, sizeof(cont.regs));
            cont.rip = res.rip;
            cont.level = res.level;
            throw cont;
        }
    } catch (...) {
        cxx_exception_stack_.erase(
            std::remove_if(cxx_exception_stack_.begin(),
                           cxx_exception_stack_.end(),
                           [level](const std::array<uint64_t, 3>& e) {
                               return (int)e[2] >= level;
                           }),
            cxx_exception_stack_.end());
        depth_--;
        std::memcpy(cpu.reg, saved_regs, sizeof(saved_regs));
        std::memcpy(cpu.ymm, saved_ymm, sizeof(saved_ymm));
        std::memcpy(cpu.zmm, saved_zmm, sizeof(saved_zmm));
        std::memcpy(cpu.k, saved_k, sizeof(saved_k));
        cpu.rip = saved_rip;
        cpu.zf = zf; cpu.sf = sf; cpu.cf = cf; cpu.of = of;
        throw;
    }
    cxx_exception_stack_.erase(
        std::remove_if(cxx_exception_stack_.begin(),
                       cxx_exception_stack_.end(),
                       [level](const std::array<uint64_t, 3>& e) {
                           return (int)e[2] >= level;
                       }),
        cxx_exception_stack_.end());
    depth_--;
    std::memcpy(cpu.reg, saved_regs, sizeof(saved_regs));
    std::memcpy(cpu.ymm, saved_ymm, sizeof(saved_ymm));
    std::memcpy(cpu.zmm, saved_zmm, sizeof(saved_zmm));
    std::memcpy(cpu.k, saved_k, sizeof(saved_k));
    cpu.rip = saved_rip;
    cpu.zf = zf; cpu.sf = sf; cpu.cf = cf; cpu.of = of;
    return result;
}
void PeRuntime::run_atexit() {
    for (uint64_t fn : atexit_) call_guest(fn, {});
    atexit_.clear();
}
std::optional<uint64_t> PeRuntime::resolve_export(const std::string& name) const {
    auto it = exports.find(name);
    if (it != exports.end()) return it->second;
    for (auto& kv : exports) {
        std::string k = kv.first;
        size_t at = k.find('@');
        if (at != std::string::npos) k = k.substr(0, at);
        while (!k.empty() && k[0] == '_') k.erase(k.begin());
        if (k == name) return kv.second;
    }
    return std::nullopt;
}

// ---- SEH / C++ exception dispatch (port of ../seh.py and the
// exception parts of ../pe_runtime.py; semantics mirror the Python
// reference, including its recorded limits: collided-unwind beyond
// continue-search, guard-page/stack-overflow recovery and BBT flag
// interpretation are not implemented) ----
namespace {
// guest stack layout: one 2 MiB region per call_guest level
std::optional<int> stack_level(uint64_t addr) {
    if (kStackBase <= addr && addr < kStackBase + kStackSize)
        return std::max(1, (int)((kStackBase + kStackSize - 1 - addr) /
                                 0x200000));
    return std::nullopt;
}
constexpr int kUwopPushNonvol = 0, kUwopAllocLarge = 1,
              kUwopAllocSmall = 2, kUwopSetFpreg = 3,
              kUwopSaveNonvol = 4, kUwopSaveNonvolFar = 5,
              kUwopEpilog = 6, kUwopSpareCode = 7,
              kUwopSaveXmm128 = 8, kUwopSaveXmm128Far = 9,
              kUwopPushMachframe = 10;
constexpr int kUnwFlagEhandler = 0x1, kUnwFlagUhandler = 0x2,
              kUnwFlagChaininfo = 0x4;
uint32_t rd_u32(const X86& cpu, uint64_t addr) {
    return (uint32_t)cpu.read_int(addr, 4);
}
int32_t rd_i32(const X86& cpu, uint64_t addr) {
    return (int32_t)rd_u32(cpu, addr);
}
}  // namespace

namespace seh {
namespace {
std::optional<UnwindInfo> parse_unwind_info(const X86& cpu,
                                            uint64_t load_base,
                                            uint32_t unwind_rva) {
    auto read_rva = [&](uint32_t rva, size_t size) {
        return cpu.read(load_base + rva, size);
    };
    std::vector<uint8_t> raw = read_rva(unwind_rva, 4);
    if (raw.size() < 4) return std::nullopt;
    UnwindInfo info;
    info.version = raw[0] & 7;
    info.flags = raw[0] >> 3;
    info.prolog_size = raw[1];
    int count = raw[2];
    info.frame_register = raw[3] & 0xF;
    info.frame_offset = (raw[3] >> 4) * 16;
    std::vector<uint8_t> codes_raw = read_rva(unwind_rva + 4, count * 2);
    for (int i = 0; i < count; ++i) {
        int off = codes_raw[2 * i];
        int op_info = codes_raw[2 * i + 1];
        info.codes.push_back({off, op_info & 0xF, op_info >> 4});
    }
    // handler RVA / chained function follows the code array, padded
    // to an even number of code slots
    uint32_t tail_rva = unwind_rva + 4 + ((count + 1) & ~1) * 2;
    if (info.flags & kUnwFlagChaininfo) {
        std::vector<uint8_t> tail = read_rva(tail_rva, 12);
        if (tail.size() == 12) {
            RuntimeFunction fn;
            std::memcpy(&fn.begin_rva, tail.data(), 4);
            std::memcpy(&fn.end_rva, tail.data() + 4, 4);
            std::memcpy(&fn.unwind_rva, tail.data() + 8, 4);
            info.chained = fn;
        }
    } else if (info.flags & (kUnwFlagEhandler | kUnwFlagUhandler)) {
        std::vector<uint8_t> tail = read_rva(tail_rva, 4);
        if (tail.size() == 4) {
            std::memcpy(&info.handler_rva, tail.data(), 4);
            info.handler_data_rva = tail_rva + 4;
        }
    }
    return info;
}
}  // namespace

int ExceptionDispatcher::load_pdata(uint32_t exc_rva, uint32_t exc_size) {
    functions.clear();
    if (!exc_rva) return 0;
    std::vector<uint8_t> raw =
        rt_->cpu.read(rt_->load_base + exc_rva, exc_size);
    for (uint32_t i = 0; i + 12 <= exc_size; i += 12) {
        RuntimeFunction fn;
        std::memcpy(&fn.begin_rva, raw.data() + i, 4);
        std::memcpy(&fn.end_rva, raw.data() + i + 4, 4);
        std::memcpy(&fn.unwind_rva, raw.data() + i + 8, 4);
        if (fn.begin_rva || fn.end_rva) functions.push_back(fn);
    }
    std::sort(functions.begin(), functions.end(),
              [](const RuntimeFunction& a, const RuntimeFunction& b) {
                  return a.begin_rva < b.begin_rva;
              });
    return (int)functions.size();
}

const RuntimeFunction* ExceptionDispatcher::lookup_function(
    uint64_t rip) const {
    uint64_t base = rt_->load_base;
    if (!base || rip < base) return nullptr;
    uint64_t rva = rip - base;
    size_t lo = 0, hi = functions.size();
    while (lo < hi) {
        size_t mid = (lo + hi) / 2;
        const RuntimeFunction& fn = functions[mid];
        if (rva < fn.begin_rva) hi = mid;
        else if (rva >= fn.end_rva) lo = mid + 1;
        else return &fn;
    }
    return nullptr;
}

std::optional<UnwindInfo> ExceptionDispatcher::unwind_info_for(
    const RuntimeFunction& fn) const {
    return parse_unwind_info(rt_->cpu, rt_->load_base, fn.unwind_rva);
}

ExceptionDispatcher::VirtualUnwind ExceptionDispatcher::virtual_unwind(
    uint64_t rip, uint64_t rsp, const uint64_t regs[16],
    const XmmSet* xmm) const {
    VirtualUnwind out;
    std::memcpy(out.caller_regs, regs, sizeof(out.caller_regs));
    if (xmm) out.caller_xmm = *xmm;
    const RuntimeFunction* fn = lookup_function(rip);
    if (!fn) {
        // leaf / host frame: return address at [rsp]
        uint64_t caller_rip = 0;
        try {
            caller_rip = rt_->cpu.read_int(rsp, 8);
        } catch (...) {
            caller_rip = 0;
        }
        out.establisher = rsp;
        out.caller_rip = caller_rip;
        out.caller_rsp = rsp + 8;
        return out;
    }
    std::optional<UnwindInfo> info = unwind_info_for(*fn);
    auto applied = apply_unwind(*fn, info ? &*info : nullptr, rip, rsp,
                                out.caller_regs, out.caller_xmm);
    out.establisher = applied[0];
    out.caller_rip = applied[1];
    out.caller_rsp = applied[2];
    out.function = *fn;
    out.unwind = info;
    return out;
}

std::array<uint64_t, 3> ExceptionDispatcher::apply_unwind(
    const RuntimeFunction& fn, const UnwindInfo* info, uint64_t rip,
    uint64_t rsp, uint64_t regs[16], XmmSet& xmm) const {
    const X86& mem = rt_->cpu;
    if (!info) {
        uint64_t caller_rip = mem.read_int(rsp, 8);
        return {rsp, caller_rip, rsp + 8};
    }
    uint64_t rva = rip - rt_->load_base;
    bool in_prolog = rva - fn.begin_rva < (uint64_t)info->prolog_size;
    uint64_t establisher;
    if (info->frame_register && !in_prolog)
        establisher = regs[info->frame_register] - info->frame_offset;
    else
        establisher = rsp;
    uint64_t cur_rsp =
        (info->frame_register && !in_prolog) ? establisher : rsp;
    auto slot_value = [&](size_t i) {
        const auto& c = info->codes[i];
        return (uint32_t)(c[0] | (c[1] << 8) | (c[2] << 12));
    };
    const auto& codes = info->codes;
    for (size_t i = 0; i < codes.size(); ++i) {
        int code_off = codes[i][0], op = codes[i][1],
            op_info = codes[i][2];
        if (in_prolog && code_off > (int64_t)(rva - fn.begin_rva))
            continue;
        if (op == kUwopPushNonvol) {
            regs[op_info] = mem.read_int(cur_rsp, 8);
            cur_rsp += 8;
        } else if (op == kUwopAllocLarge) {
            uint64_t size;
            if (op_info == 0) {
                size = (uint64_t)slot_value(i + 1) * 8;
                i += 1;
            } else {
                size = slot_value(i + 1) |
                       ((uint64_t)slot_value(i + 2) << 16);
                i += 2;
            }
            cur_rsp += size;
        } else if (op == kUwopAllocSmall) {
            cur_rsp += (op_info + 1) * 8;
        } else if (op == kUwopSetFpreg) {
            cur_rsp = establisher;
        } else if (op == kUwopSaveNonvol || op == kUwopSaveNonvolFar) {
            uint64_t off;
            if (op == kUwopSaveNonvol) {
                off = (uint64_t)slot_value(i + 1) * 8;
                i += 1;
            } else {
                off = slot_value(i + 1) |
                      ((uint64_t)slot_value(i + 2) << 16);
                i += 2;
            }
            regs[op_info] = mem.read_int(establisher + off, 8);
        } else if (op == kUwopSaveXmm128 || op == kUwopSaveXmm128Far) {
            uint64_t off;
            if (op == kUwopSaveXmm128) {
                off = (uint64_t)slot_value(i + 1) * 8;
                i += 1;
            } else {
                off = slot_value(i + 1) |
                      ((uint64_t)slot_value(i + 2) << 16);
                i += 2;
            }
            if (op_info < 16) {
                xmm[op_info][0] = mem.read_int(establisher + off, 8);
                xmm[op_info][1] = mem.read_int(establisher + off + 8, 8);
            }
        } else if (op == kUwopPushMachframe) {
            // [rsp]=error code?, rip, cs, eflags, rsp, ss
            uint64_t base = cur_rsp + (op_info ? 8 : 0);
            uint64_t mach_rip = mem.read_int(base, 8);
            uint64_t mach_rsp = mem.read_int(base + 24, 8);
            regs[4] = mach_rsp;
            return {establisher, mach_rip, mach_rsp};
        }
        // UWOP_EPILOG / SPARE: no register effect in this model
    }
    if (info->chained) {
        std::optional<UnwindInfo> chained_info =
            unwind_info_for(*info->chained);
        auto applied = apply_unwind(*info->chained,
                                    chained_info ? &*chained_info
                                                 : nullptr,
                                    rip, cur_rsp, regs, xmm);
        return {establisher, applied[1], applied[2]};
    }
    uint64_t caller_rip = mem.read_int(cur_rsp, 8);
    return {establisher, caller_rip, cur_rsp + 8};
}

void ExceptionDispatcher::build_frames(GuestExceptionSignal& signal,
                                       const Context& context, int level,
                                       uint64_t halt_addr) {
    uint64_t rip = context.rip, rsp = context.rsp;
    uint64_t regs[16];
    std::memcpy(regs, context.regs, sizeof(regs));
    XmmSet xmm = context.xmm;
    std::set<std::pair<uint64_t, uint64_t>> seen;
    for (int n = 0; n < 512; ++n) {
        if (rip == 0 || rip == halt_addr || seen.count({rip, rsp}))
            break;
        seen.insert({rip, rsp});
        Frame frame;
        frame.index = (int)signal.frames.size();
        frame.rip = rip;
        frame.rsp = rsp;
        std::memcpy(frame.regs, regs, sizeof(frame.regs));
        frame.establisher = rsp;
        frame.level = level;
        frame.xmm = xmm;
        VirtualUnwind vu;
        try {
            vu = virtual_unwind(rip, rsp, regs, &xmm);
        } catch (...) {
            break;
        }
        frame.establisher = vu.establisher;
        // a frame belongs to the call_guest level whose stack region
        // holds its establisher (e.g. a catch funclet runs on a
        // deeper stack but its parent frame is shallower)
        if (auto lvl = stack_level(vu.establisher)) frame.level = *lvl;
        frame.function = vu.function;
        frame.unwind = vu.unwind;
        frame.caller_rip = vu.caller_rip;
        frame.caller_rsp = vu.caller_rsp;
        std::memcpy(frame.caller_regs, vu.caller_regs,
                    sizeof(frame.caller_regs));
        if (vu.unwind && vu.unwind->handler_rva) {
            frame.handler_addr = rt_->load_base + vu.unwind->handler_rva;
            frame.handler_data_addr =
                rt_->load_base + vu.unwind->handler_data_rva;
        }
        signal.frames.push_back(frame);
        if (vu.caller_rip == 0 || vu.caller_rip == halt_addr) break;
        rip = vu.caller_rip;
        rsp = vu.caller_rsp;
        std::memcpy(regs, vu.caller_regs, sizeof(regs));
        xmm = vu.caller_xmm;
    }
}

uint64_t ExceptionDispatcher::write_exception_record(
    const GuestExceptionSignal& signal,
    std::optional<uint32_t> flags_override) {
    uint64_t addr = rt_->alloc(0x98, 16);
    uint32_t flags = flags_override.value_or(signal.flags);
    std::vector<uint8_t> rec(0x98, 0);
    auto put32 = [&](size_t off, uint32_t v) {
        std::memcpy(rec.data() + off, &v, 4);
    };
    auto put64 = [&](size_t off, uint64_t v) {
        std::memcpy(rec.data() + off, &v, 8);
    };
    put32(0, signal.code);
    put32(4, flags);
    put64(8, 0);  // next record
    put64(16, signal.address);
    size_t nparams = std::min<size_t>(signal.params.size(), 15);
    put32(24, (uint32_t)nparams);
    for (size_t i = 0; i < nparams; ++i)
        put64(32 + 8 * i, signal.params[i]);
    rt_->cpu.write(addr, rec.data(), rec.size());
    return addr;
}

uint64_t ExceptionDispatcher::write_context(const Frame& frame) {
    uint64_t addr = rt_->alloc(0x4D0, 16);
    std::vector<uint8_t> ctx(0x4D0, 0);
    auto put32 = [&](size_t off, uint32_t v) {
        std::memcpy(ctx.data() + off, &v, 4);
    };
    auto put64 = [&](size_t off, uint64_t v) {
        std::memcpy(ctx.data() + off, &v, 8);
    };
    put32(0x30, 0x10000B);  // CONTEXT_AMD64|...
    put32(0x34, rt_->cpu.mxcsr);
    // rax rcx rdx rbx rsp rbp rsi rdi r8..r15 at 0x78 + 8*index
    for (int i = 0; i < 16; ++i) put64(0x78 + 8 * i, frame.regs[i]);
    put64(0xF8, frame.rip);
    for (int i = 0; i < 16; ++i) {
        put64(0x1A0 + i * 16, frame.xmm[i][0]);
        put64(0x1A8 + i * 16, frame.xmm[i][1]);
    }
    rt_->cpu.write(addr, ctx.data(), ctx.size());
    return addr;
}

std::pair<std::array<uint64_t, 16>, uint64_t>
ExceptionDispatcher::read_context(uint64_t addr) const {
    std::array<uint64_t, 16> regs;
    for (int i = 0; i < 16; ++i)
        regs[i] = rt_->cpu.read_int(addr + 0x78 + 8 * i, 8);
    uint64_t rip = rt_->cpu.read_int(addr + 0xF8, 8);
    return {regs, rip};
}

uint64_t ExceptionDispatcher::write_dispatcher_context(
    const Frame& frame, uint64_t context_addr,
    uint64_t /*exception_record_addr*/) {
    uint64_t addr = rt_->alloc(0x50, 16);
    std::vector<uint8_t> dc(0x50, 0);
    auto put64 = [&](size_t off, uint64_t v) {
        std::memcpy(dc.data() + off, &v, 8);
    };
    put64(0x00, frame.rip);          // ControlPc
    put64(0x08, rt_->load_base);     // ImageBase
    uint64_t fn_addr = 0;
    if (frame.function) {
        fn_addr = rt_->alloc(12, 16);
        uint32_t fields[3] = {frame.function->begin_rva,
                              frame.function->end_rva,
                              frame.function->unwind_rva};
        rt_->cpu.write(fn_addr, (const uint8_t*)fields, 12);
    }
    put64(0x10, fn_addr);            // FunctionEntry
    put64(0x18, frame.establisher);
    put64(0x20, 0);                  // TargetIp
    put64(0x28, context_addr);
    put64(0x30, frame.handler_addr);
    put64(0x38, frame.handler_data_addr);
    put64(0x40, 0);                  // HistoryTable
    // ScopeIndex (u32 at 0x48) stays 0
    rt_->cpu.write(addr, dc.data(), dc.size());
    return addr;
}

uint64_t ExceptionDispatcher::add_vectored_handler(
    uint64_t first, uint64_t addr, bool continue_handler) {
    if (!addr) return 0;
    uint64_t handle = next_vectored_handle_;
    next_vectored_handle_ += 0x10;
    auto& lst = continue_handler ? continue_handlers
                                 : vectored_handlers;
    if (first) lst.insert(lst.begin(), {handle, addr});
    else lst.push_back({handle, addr});
    return handle;
}

uint64_t ExceptionDispatcher::remove_vectored_handler(
    uint64_t handle, bool continue_handler) {
    auto& lst = continue_handler ? continue_handlers
                                 : vectored_handlers;
    for (size_t i = 0; i < lst.size(); ++i) {
        if (lst[i].first == handle) {
            lst.erase(lst.begin() + i);
            return 1;
        }
    }
    return 0;
}

DispatchResult ExceptionDispatcher::run_vectored_handlers(
    GuestExceptionSignal& signal, int level, bool continue_handler) {
    DispatchResult none;
    std::vector<std::pair<uint64_t, uint64_t>> handlers;
    if (continue_handler) {
        if (signal.continue_done) return none;
        signal.continue_done = true;
        handlers = continue_handlers;
    } else {
        if (signal.vectored_done) return none;
        signal.vectored_done = true;
        handlers = vectored_handlers;
    }
    if (handlers.empty() || !signal.fault_context) return none;
    const Context& ctx = *signal.fault_context;
    Frame frame;
    frame.index = -1;
    frame.rip = ctx.rip;
    frame.rsp = ctx.rsp;
    std::memcpy(frame.regs, ctx.regs, sizeof(frame.regs));
    frame.establisher = ctx.rsp;
    frame.level = level;
    frame.xmm = ctx.xmm;
    for (auto& [handle, addr] : handlers) {
        (void)handle;
        uint64_t rec = write_exception_record(signal);
        uint64_t ctx_addr = write_context(frame);
        uint64_t pointers = rt_->alloc(16, 16);
        uint64_t pair[2] = {rec, ctx_addr};
        rt_->cpu.write(pointers, (const uint8_t*)pair, 16);
        uint64_t raw = rt_->call_guest(addr, {pointers}) & 0xFFFFFFFFull;
        int64_t result = raw >> 31 ? (int64_t)raw - (1ll << 32)
                                   : (int64_t)raw;
        dispatch_log.push_back(
            {signal.code, addr,
             continue_handler ? "vectored-continue" : "vectored",
             result, true});
        if (result == -1) {  // EXCEPTION_CONTINUE_EXECUTION
            if (signal.flags & kNoncontinuable) {
                signal.unhandled_reason =
                    "vectored continue-execution on "
                    "noncontinuable exception";
                return none;
            }
            auto [regs, rip] = read_context(ctx_addr);
            DispatchResult out;
            out.kind = DispatchResult::Continue;
            std::memcpy(out.regs, regs.data(), sizeof(out.regs));
            out.rip = rip;
            out.level = level;
            return out;
        }
        // EXCEPTION_CONTINUE_SEARCH (0) or anything else: next
    }
    return none;
}

DispatchResult ExceptionDispatcher::dispatch_search(
    GuestExceptionSignal& signal) {
    DispatchResult none;
    while (signal.search_pos < signal.frames.size()) {
        Frame frame = signal.frames[signal.search_pos];
        signal.search_pos += 1;
        if (!frame.handler_addr) continue;
        if (!frame.unwind ||
            !(frame.unwind->flags & kUnwFlagEhandler))
            continue;
        uint64_t rec = write_exception_record(signal);
        uint64_t ctx_addr = write_context(frame);
        uint64_t dc_addr =
            write_dispatcher_context(frame, ctx_addr, rec);
        // stash for host handlers (__C_specific_handler etc.)
        rt_->dispatch_signal_ = &signal;
        rt_->dispatch_frame_ = frame;
        uint64_t disposition;
        try {
            disposition = rt_->call_guest(
                frame.handler_addr,
                {rec, frame.establisher, ctx_addr, dc_addr});
        } catch (ExecuteHandlerSignal& target) {
            rt_->dispatch_signal_ = nullptr;
            rt_->dispatch_frame_ = std::nullopt;
            if (target.frame_index < 0)
                target.frame_index = frame.index;
            if (target.level < 0) target.level = frame.level;
            dispatch_log.push_back(
                {signal.code, frame.rip, "execute-handler", 0, false});
            DispatchResult out;
            out.kind = DispatchResult::Execute;
            out.target = std::move(target);
            return out;
        } catch (...) {
            rt_->dispatch_signal_ = nullptr;
            rt_->dispatch_frame_ = std::nullopt;
            throw;
        }
        rt_->dispatch_signal_ = nullptr;
        rt_->dispatch_frame_ = std::nullopt;
        disposition &= 0xFFFFFFFFull;
        if (disposition == kContinueExecution) {
            if (signal.flags & kNoncontinuable) {
                signal.unhandled_reason =
                    "continue-execution on noncontinuable exception";
                return none;
            }
            auto [regs, rip] = read_context(ctx_addr);
            dispatch_log.push_back({signal.code, frame.rip,
                                    "continue-execution", 0, false});
            DispatchResult out;
            out.kind = DispatchResult::Continue;
            std::memcpy(out.regs, regs.data(), sizeof(out.regs));
            out.rip = rip;
            out.level = frame.level;
            return out;
        }
        if (disposition == kCollidedUnwindDisp) {
            // recorded; treated as continue-search (see seh.py)
            dispatch_log.push_back(
                {signal.code, frame.rip, "collided-unwind", 0, false});
            continue;
        }
        // ContinueSearch / NestedException: keep searching
    }
    return none;
}

void ExceptionDispatcher::unwind_to_target(
    GuestExceptionSignal& signal, ExecuteHandlerSignal& target) {
    for (int i = 0; i < target.frame_index &&
                    i < (int)signal.frames.size();
         ++i) {
        Frame frame = signal.frames[i];
        if (!frame.handler_addr) continue;
        if (!frame.unwind ||
            !(frame.unwind->flags & kUnwFlagUhandler))
            continue;
        uint64_t rec = write_exception_record(
            signal, signal.flags | kUnwinding);
        uint64_t ctx_addr = write_context(frame);
        uint64_t dc_addr =
            write_dispatcher_context(frame, ctx_addr, rec);
        rt_->dispatch_signal_ = &signal;
        rt_->dispatch_frame_ = frame;
        try {
            rt_->call_guest(frame.handler_addr,
                            {rec, frame.establisher, ctx_addr, dc_addr});
        } catch (const ExecuteHandlerSignal&) {
            // a handler redirecting during unwind: recorded, the
            // original target still wins in this model
            dispatch_log.push_back({signal.code, frame.rip,
                                    "unwind-redirect-ignored", 0,
                                    false});
        } catch (...) {
            rt_->dispatch_signal_ = nullptr;
            rt_->dispatch_frame_ = std::nullopt;
            throw;
        }
        rt_->dispatch_signal_ = nullptr;
        rt_->dispatch_frame_ = std::nullopt;
    }
    for (auto& action : target.pending) action(*rt_);
    target.pending_done = true;
}

}  // namespace seh

// ---- PeRuntime exception plumbing (pe_runtime.py) ----
seh::Context PeRuntime::snapshot_context(
    std::optional<uint64_t> rip) const {
    seh::Context ctx;
    std::memcpy(ctx.regs, cpu.reg, sizeof(ctx.regs));
    ctx.rip = rip.value_or(cpu.rip);
    ctx.rsp = cpu.reg[4];
    for (int i = 0; i < 16; ++i) {
        ctx.xmm[i][0] = cpu.ymm[i].w[0];
        ctx.xmm[i][1] = cpu.ymm[i].w[1];
    }
    return ctx;
}

seh::GuestExceptionSignal PeRuntime::trap_signal(
    const GuestMemoryError& exc) const {
    seh::GuestExceptionSignal signal;
    signal.code = seh::kAccessViolation;
    signal.flags = 0;
    signal.address = cpu.rip;
    signal.params = {(uint64_t)(exc.perm == 'w' ? 1 : 0), exc.va};
    signal.context = snapshot_context();
    signal.fault_context = signal.context;
    return signal;
}

seh::GuestExceptionSignal PeRuntime::trap_signal(const Trap& exc) const {
    uint32_t code;
    if (exc.kind == "int3") code = seh::kBreakpoint;
    else if (exc.kind == "ud2" || exc.kind == "ud0/ud1")
        code = seh::kIllegalInstruction;
    else if (exc.kind == "divide-error")
        code = seh::kIntDivideByZero;
    else if (exc.kind == "int1") code = 0x80000004;
    else code = seh::kIllegalInstruction;
    seh::GuestExceptionSignal signal;
    signal.code = code;
    signal.flags = 0;
    signal.address = exc.rip;
    signal.context = snapshot_context(exc.rip);
    signal.fault_context = signal.context;
    return signal;
}

seh::DispatchResult PeRuntime::dispatch(
    seh::GuestExceptionSignal& signal, int level,
    const std::optional<seh::Context>& continuation) {
    // vectored exception handlers run before any frame handler,
    // once per exception (innermost segment first)
    seh::DispatchResult vec =
        dispatcher.run_vectored_handlers(signal, level);
    if (vec.kind != seh::DispatchResult::None) return vec;
    if (signal.context)
        dispatcher.build_frames(signal, *signal.context, level,
                                kHaltAddr);
    signal.context = continuation;
    seh::DispatchResult result = dispatcher.dispatch_search(signal);
    if (result.kind != seh::DispatchResult::Execute) return result;
    dispatcher.unwind_to_target(signal, result.target);
    if (!result.target.target_rip && cxx_resume_addr_) {
        result.target.target_rip = cxx_resume_addr_;
        cxx_resume_addr_ = 0;
    }
    signal.target = result.target;
    return result;
}

seh::DispatchResult PeRuntime::run_unhandled_filter(
    seh::GuestExceptionSignal& signal, int level) {
    seh::DispatchResult none;
    if (!unhandled_filter_ || !signal.fault_context) return none;
    const seh::Context& ctx = *signal.fault_context;
    seh::Frame frame;
    frame.index = -1;
    frame.rip = ctx.rip;
    frame.rsp = ctx.rsp;
    std::memcpy(frame.regs, ctx.regs, sizeof(frame.regs));
    frame.establisher = ctx.rsp;
    frame.level = level;
    frame.xmm = ctx.xmm;
    uint64_t rec = dispatcher.write_exception_record(signal);
    uint64_t ctx_addr = dispatcher.write_context(frame);
    uint64_t pointers = alloc(16, 16);
    uint64_t pair[2] = {rec, ctx_addr};
    cpu.write(pointers, (const uint8_t*)pair, 16);
    uint64_t raw = call_guest(unhandled_filter_, {pointers}) &
                   0xFFFFFFFFull;
    int64_t result = raw >> 31 ? (int64_t)raw - (1ll << 32)
                               : (int64_t)raw;
    dispatcher.dispatch_log.push_back(
        {signal.code, unhandled_filter_, "unhandled-filter", result,
         true});
    if (result == -1 && !(signal.flags & seh::kNoncontinuable)) {
        auto [regs, rip] = dispatcher.read_context(ctx_addr);
        seh::DispatchResult out;
        out.kind = seh::DispatchResult::Continue;
        std::memcpy(out.regs, regs.data(), sizeof(out.regs));
        out.rip = rip;
        out.level = level;
        return out;
    }
    signal.unhandled_reason =
        "unhandled filter returned " + std::to_string(result);
    return none;
}

bool PeRuntime::apply_execute_target(seh::ExecuteHandlerSignal& target,
                                     int level) {
    if (target.level != -1 && target.level != level) return false;
    if (!target.pending_done) {
        for (auto& action : target.pending) action(*this);
        target.pending_done = true;
    }
    if (!target.target_rip && cxx_resume_addr_) {
        target.target_rip = cxx_resume_addr_;
        cxx_resume_addr_ = 0;
    }
    apply_target(target);
    return true;
}

void PeRuntime::apply_target(const seh::ExecuteHandlerSignal& target) {
    std::memcpy(cpu.reg, target.regs, sizeof(cpu.reg));
    cpu.reg[4] = target.rsp;
    if (target.rax) cpu.reg[0] = *target.rax;
    cpu.rip = target.target_rip;
}

bool PeRuntime::resume(seh::DispatchResult& result, int level) {
    if (result.kind == seh::DispatchResult::Continue) {
        if (result.level != level) return false;
        std::memcpy(cpu.reg, result.regs, sizeof(cpu.reg));
        cpu.rip = result.rip;
        return true;
    }
    if (result.target.level != level) return false;
    apply_target(result.target);
    return true;
}

uint64_t PeRuntime::call_funclet(uint64_t addr,
                                 const std::vector<uint64_t>& args,
                                 uint64_t establisher) {
    active_establishers_.push_back(establisher);
    try {
        uint64_t result = call_guest(addr, args);
        active_establishers_.pop_back();
        return result;
    } catch (...) {
        active_establishers_.pop_back();
        throw;
    }
}

uint64_t PeRuntime::effective_establisher(uint64_t establisher) const {
    if (!active_establishers_.empty()) {
        uint64_t parent = active_establishers_.back();
        if (stack_level(parent) &&
            stack_level(establisher) != stack_level(parent))
            return parent;
    }
    return establisher;
}

// ---- __C_specific_handler scope-table semantics (seh.py) ----
uint32_t PeRuntime::c_specific_handler(X86& c) {
    uint64_t rec_addr = c.arg(0), establisher = c.arg(1),
             ctx_addr = c.arg(2), dc_addr = c.arg(3);
    uint32_t code = rd_u32(cpu, rec_addr);
    uint32_t flags = rd_u32(cpu, rec_addr + 4);
    uint64_t control_pc = cpu.read_int(dc_addr, 8);
    uint64_t handler_data = cpu.read_int(dc_addr + 0x38, 8);
    uint64_t image_base = cpu.read_int(dc_addr + 8, 8);
    if (!image_base) image_base = load_base;
    uint32_t count = rd_u32(cpu, handler_data);
    struct Entry { uint32_t begin, end, handler, jump; };
    std::vector<Entry> entries;
    for (uint32_t i = 0; i < std::min<uint32_t>(count, 4096); ++i) {
        uint64_t at = handler_data + 4 + i * 16;
        entries.push_back({rd_u32(cpu, at), rd_u32(cpu, at + 4),
                           rd_u32(cpu, at + 8), rd_u32(cpu, at + 12)});
    }
    establisher = effective_establisher(establisher);
    uint64_t pc_rva = control_pc - image_base;
    std::vector<Entry> covering;
    for (auto& e : entries)
        if (e.begin <= pc_rva && pc_rva < e.end) covering.push_back(e);

    if (flags & (seh::kUnwinding | seh::kExitUnwind)) {
        for (auto& e : covering) {
            if (e.jump == 0 && e.handler != 0 && e.handler != 1 &&
                e.handler != 0xFFFFFFFF) {
                // finally funclet: rdx = establisher frame
                call_funclet(image_base + e.handler,
                             {0, establisher}, establisher);
            }
        }
        return seh::kContinueSearch;
    }

    for (auto& e : covering) {
        if (e.jump == 0) continue;
        int32_t decision;
        if (e.handler == 1) {
            decision = 1;
        } else if (e.handler == 0xFFFFFFFF) {
            decision = -1;
        } else if (e.handler == 0) {
            continue;
        } else {
            // filter funclet(rcx = EXCEPTION_POINTERS*,
            // rdx = establisher)
            uint64_t pointers = alloc(16, 16);
            uint64_t pair[2] = {rec_addr, ctx_addr};
            cpu.write(pointers, (const uint8_t*)pair, 16);
            uint64_t result = call_funclet(
                image_base + e.handler, {pointers, establisher},
                establisher);
            decision = (int32_t)(result & 0xFFFFFFFFull);
        }
        if (decision == 1) {
            std::optional<seh::Frame> signal_frame = dispatch_frame_;
            // finally funclets whose scope is inside the chosen
            // __except scope run before the handler block; a finally
            // scope enclosing the __except does not
            std::vector<uint32_t> pending_finally;
            for (auto& f : covering) {
                if (f.jump == 0 && f.handler != 0 && f.handler != 1 &&
                    f.handler != 0xFFFFFFFF && e.begin <= f.begin &&
                    f.end <= e.end)
                    pending_finally.push_back(f.handler);
            }
            seh::ExecuteHandlerSignal target;
            target.frame_index =
                signal_frame ? signal_frame->index : -1;
            target.target_rip = image_base + e.jump;
            if (signal_frame)
                std::memcpy(target.regs, signal_frame->regs,
                            sizeof(target.regs));
            else
                std::memcpy(target.regs, c.reg, sizeof(target.regs));
            target.rsp = establisher;
            target.rax = code;
            for (uint32_t fin : pending_finally) {
                target.pending.push_back(
                    [fin, establisher, image_base](PeRuntime& rt) {
                        rt.call_funclet(image_base + fin,
                                        {0, establisher}, establisher);
                    });
            }
            auto lvl = stack_level(establisher);
            target.level = lvl ? *lvl
                               : (signal_frame ? signal_frame->level
                                               : -1);
            throw target;
        }
        if (decision == -1) return seh::kContinueExecution;
        // decision == 0: keep searching outer scopes / frames;
        // finally funclets inside a rejected scope do not run yet
        // (they run if an outer handler executes, via the unwind
        // phase)
    }
    return seh::kContinueSearch;
}

// ---- __CxxFrameHandler3 FuncInfo semantics (seh.py) ----
namespace {
struct CxxHandlerEntry {
    uint32_t adjectives = 0, disp_type = 0;
    int32_t disp_catch_obj = 0;
    uint32_t disp_handler = 0, disp_frame = 0;
};
struct CxxTryBlock {
    int32_t try_low = 0, try_high = 0, catch_high = 0;
    std::vector<CxxHandlerEntry> handlers;
};
struct CxxFuncInfo {
    uint32_t magic = 0;
    int32_t max_state = 0;
    std::vector<std::pair<int32_t, uint32_t>> unwind_map;
    std::vector<CxxTryBlock> try_blocks;
    std::vector<std::pair<uint32_t, int32_t>> ip_map;
    int32_t state_for_ip(uint64_t pc_rva) const {
        int32_t state = -1;
        for (auto& [ip, st] : ip_map) {
            if (pc_rva >= ip) state = st;
            else break;
        }
        return state;
    }
};
CxxFuncInfo parse_cxx_func_info(PeRuntime& rt, uint64_t addr) {
    const X86& mem = rt.cpu;
    uint64_t base = rt.load_base;
    CxxFuncInfo info;
    info.magic = rd_u32(mem, addr);
    info.max_state = rd_i32(mem, addr + 4);
    int32_t disp_unwind_map = rd_i32(mem, addr + 8);
    int32_t n_try_blocks = rd_i32(mem, addr + 12);
    int32_t disp_try_block_map = rd_i32(mem, addr + 16);
    int32_t n_ip_map = rd_i32(mem, addr + 20);
    int32_t disp_ip_map = rd_i32(mem, addr + 24);
    if (disp_unwind_map) {
        uint64_t at = base + disp_unwind_map;
        for (int32_t i = 0; i < std::max(info.max_state, 0); ++i)
            info.unwind_map.push_back(
                {rd_i32(mem, at + i * 8), rd_u32(mem, at + i * 8 + 4)});
    }
    if (disp_try_block_map) {
        uint64_t at = base + disp_try_block_map;
        for (int32_t i = 0; i < std::max(n_try_blocks, 0); ++i) {
            CxxTryBlock tb;
            uint64_t e = at + i * 20;
            tb.try_low = rd_i32(mem, e);
            tb.try_high = rd_i32(mem, e + 4);
            tb.catch_high = rd_i32(mem, e + 8);
            int32_t n_catches = rd_i32(mem, e + 12);
            uint32_t disp_handlers = rd_u32(mem, e + 16);
            if (disp_handlers) {
                uint64_t haddr = base + disp_handlers;
                for (int32_t j = 0; j < n_catches; ++j) {
                    uint64_t h = haddr + j * 20;
                    CxxHandlerEntry entry;
                    entry.adjectives = rd_u32(mem, h);
                    entry.disp_type = rd_u32(mem, h + 4);
                    entry.disp_catch_obj = rd_i32(mem, h + 8);
                    entry.disp_handler = rd_u32(mem, h + 12);
                    entry.disp_frame = rd_u32(mem, h + 16);
                    tb.handlers.push_back(entry);
                }
            }
            info.try_blocks.push_back(std::move(tb));
        }
    }
    if (disp_ip_map) {
        uint64_t at = base + disp_ip_map;
        for (int32_t i = 0; i < std::max(n_ip_map, 0); ++i)
            info.ip_map.push_back(
                {rd_u32(mem, at + i * 8), rd_i32(mem, at + i * 8 + 4)});
    }
    return info;
}
std::optional<std::string> type_name(PeRuntime& rt, uint64_t addr) {
    if (!addr) return std::nullopt;
    return rt.cpu.read_cstr(addr + 16, 512);
}
struct Catchable {
    uint32_t properties = 0;
    std::optional<std::string> type_name;
    int32_t mdisp = 0, pdisp = 0, vdisp = 0, size = 0;
    uint64_t copy_fn = 0;
};
struct ThrowInfo {
    uint32_t attributes = 0;
    uint64_t unwind_fn = 0;
    std::vector<Catchable> catchables;
};
ThrowInfo parse_throw_info(PeRuntime& rt, uint64_t addr) {
    const X86& mem = rt.cpu;
    uint64_t base = rt.load_base;
    ThrowInfo info;
    info.attributes = rd_u32(mem, addr);
    uint32_t disp_unwind_fn = rd_u32(mem, addr + 4);
    uint32_t disp_catchable_array = rd_u32(mem, addr + 12);
    info.unwind_fn = disp_unwind_fn ? base + disp_unwind_fn : 0;
    if (disp_catchable_array) {
        uint64_t at = base + disp_catchable_array;
        int32_t count = rd_i32(mem, at);
        for (int32_t i = 0; i < std::max(count, 0); ++i) {
            uint32_t disp = rd_u32(mem, at + 4 + i * 4);
            if (!disp) continue;
            uint64_t caddr = base + disp;
            Catchable c;
            c.properties = rd_u32(mem, caddr);
            uint32_t disp_type = rd_u32(mem, caddr + 4);
            c.type_name = disp_type ? type_name(rt, base + disp_type)
                                    : std::nullopt;
            c.mdisp = rd_i32(mem, caddr + 8);
            c.pdisp = rd_i32(mem, caddr + 12);
            c.vdisp = rd_i32(mem, caddr + 16);
            c.size = rd_i32(mem, caddr + 20);
            uint32_t disp_copy_fn = rd_u32(mem, caddr + 24);
            c.copy_fn = disp_copy_fn ? base + disp_copy_fn : 0;
            info.catchables.push_back(std::move(c));
        }
    }
    return info;
}
uint64_t adjust_object(PeRuntime& rt, uint64_t obj_addr,
                       const Catchable& catchable) {
    uint64_t addr = obj_addr + catchable.mdisp;
    if (catchable.pdisp >= 0) {
        // virtual base: vbtable pointer at obj+pdisp, offset at
        // +vdisp
        uint64_t vbtable =
            rt.cpu.read_int(obj_addr + catchable.pdisp, 8);
        int32_t off = rd_i32(rt.cpu, vbtable + catchable.vdisp);
        addr = obj_addr + catchable.pdisp + off;
    }
    return addr;
}
// exception-object copy into the catch slot (shared by the
// FuncInfo and FuncInfo4 catch actions)
void copy_exception_object(PeRuntime& rt, uint64_t catch_slot,
                           uint64_t obj_addr,
                           const Catchable& matched, bool is_reference) {
    uint64_t adjusted = adjust_object(rt, obj_addr, matched);
    if (is_reference) {
        rt.cpu.write_raw_int(catch_slot, adjusted, 8);
    } else if (matched.copy_fn) {
        rt.call_guest(matched.copy_fn, {catch_slot, adjusted});
    } else if (matched.size > 0) {
        auto bytes = rt.cpu.read(adjusted, matched.size);
        rt.cpu.write(catch_slot, bytes.data(), bytes.size());
    }
}
}  // namespace

uint32_t PeRuntime::cxx_frame_handler3(X86& c) {
    uint64_t rec_addr = c.arg(0), establisher = c.arg(1),
             dc_addr = c.arg(3);
    uint32_t code = rd_u32(cpu, rec_addr);
    uint32_t flags = rd_u32(cpu, rec_addr + 4);
    uint64_t control_pc = cpu.read_int(dc_addr, 8);
    uint64_t handler_data = cpu.read_int(dc_addr + 0x38, 8);
    uint64_t base = load_base;
    establisher = effective_establisher(establisher);
    if (code != seh::kCppExceptionCode) return seh::kContinueSearch;
    // x64 handler data is the RVA of the FuncInfo structure (some
    // producers inline it; accept both)
    uint32_t first = rd_u32(cpu, handler_data);
    uint64_t func_info_addr =
        (first == 0x19930520 || first == 0x19930521 ||
         first == 0x19930522)
            ? handler_data
            : base + first;
    CxxFuncInfo func_info = parse_cxx_func_info(*this, func_info_addr);
    if (func_info.magic != 0x19930520 &&
        func_info.magic != 0x19930521 &&
        func_info.magic != 0x19930522) {
        char buf[64];
        snprintf(buf, sizeof(buf), "FuncInfo magic 0x%08x",
                 func_info.magic);
        dispatcher.missing_handlers.push_back(buf);
        return seh::kContinueSearch;
    }
    int32_t state = func_info.state_for_ip(control_pc - base);

    auto local_unwind_actions = [&](int32_t from_state,
                                    int32_t to_state) {
        std::vector<std::function<void(PeRuntime&)>> actions;
        int32_t st = from_state;
        int guard = 0;
        while (st > to_state && st >= 0 && guard < 10000) {
            guard += 1;
            if (st >= (int32_t)func_info.unwind_map.size()) break;
            auto [next_state, action_rva] = func_info.unwind_map[st];
            if (action_rva) {
                actions.push_back(
                    [action_rva, establisher, base](PeRuntime& rt) {
                        rt.call_funclet(base + action_rva,
                                        {0, establisher}, establisher);
                    });
            }
            if (next_state >= st) break;
            st = next_state;
        }
        return actions;
    };

    if (flags & (seh::kUnwinding | seh::kExitUnwind)) {
        for (auto& action : local_unwind_actions(state, -1))
            action(*this);
        return seh::kContinueSearch;
    }

    uint64_t obj_addr = cpu.read_int(rec_addr + 32 + 8, 8);
    uint64_t throw_info_addr = cpu.read_int(rec_addr + 32 + 16, 8);
    if (!throw_info_addr) return seh::kContinueSearch;
    ThrowInfo throw_info = parse_throw_info(*this, throw_info_addr);

    for (auto& tb : func_info.try_blocks) {
        if (!(tb.try_low <= state && state <= tb.try_high)) continue;
        for (auto& handler : tb.handlers) {
            uint32_t adjectives = handler.adjectives;
            bool is_ellipsis = (adjectives & 0x40) ||
                               handler.disp_type == 0;
            std::optional<std::string> catch_name =
                handler.disp_type
                    ? type_name(*this, base + handler.disp_type)
                    : std::nullopt;
            std::optional<Catchable> matched;
            if (is_ellipsis) {
                if (!throw_info.catchables.empty())
                    matched = throw_info.catchables[0];
            } else {
                for (auto& catchable : throw_info.catchables) {
                    if (catchable.type_name == catch_name) {
                        matched = catchable;
                        break;
                    }
                }
            }
            if (!matched && !is_ellipsis) continue;
            // catch found: local unwind to the try-low state,
            // exception-object copy, catch funclet
            std::optional<seh::Frame> signal_frame = dispatch_frame_;
            seh::ExecuteHandlerSignal target;
            target.pending =
                local_unwind_actions(state, tb.try_low - 1);
            uint64_t catch_slot = establisher + handler.disp_catch_obj;
            bool is_reference = adjectives & 0x08;
            int frame_level = signal_frame ? signal_frame->level : 0;
            uint32_t disp_handler = handler.disp_handler;
            target.pending.push_back(
                [matched, catch_slot, obj_addr, is_reference,
                 is_ellipsis, throw_info_addr, frame_level,
                 disp_handler, establisher, base](PeRuntime& rt) {
                    if (matched && !is_ellipsis)
                        copy_exception_object(rt, catch_slot, obj_addr,
                                              *matched, is_reference);
                    // current exception stays visible for rethrow
                    // during the whole catch block; the runtime pops
                    // it when the owning call_guest level returns
                    rt.cxx_exception_stack_.push_back(
                        {obj_addr, throw_info_addr,
                         (uint64_t)(int64_t)frame_level});
                    uint64_t resume = rt.call_funclet(
                        base + disp_handler, {0, establisher},
                        establisher);
                    // catch funclet returns the resume address in
                    // rax; stash it for the dispatcher target
                    rt.cxx_resume_addr_ = resume;
                });
            target.frame_index =
                signal_frame ? signal_frame->index : -1;
            target.target_rip = 0;  // filled from cxx_resume_addr_
            if (signal_frame)
                std::memcpy(target.regs, signal_frame->regs,
                            sizeof(target.regs));
            else
                std::memcpy(target.regs, c.reg, sizeof(target.regs));
            target.rsp = establisher;
            auto lvl = stack_level(establisher);
            target.level = lvl ? *lvl
                               : (signal_frame ? signal_frame->level
                                               : -1);
            throw target;
        }
    }
    return seh::kContinueSearch;
}

// ---- __CxxFrameHandler4 FuncInfo4 (compressed) semantics (seh.py)
namespace {
constexpr int kFh4IsCatch = 0x01, kFh4IsSeparated = 0x02,
              kFh4Bbt = 0x04, kFh4UnwindMap = 0x08,
              kFh4TryblockMap = 0x10, kFh4Ehs = 0x20,
              kFh4NoExcept = 0x40;
constexpr int kFh4UnwindNoHandler = 0, kFh4UnwindDtorObj = 1,
              kFh4UnwindDtorPtr = 2, kFh4UnwindFrame = 3;

struct Fh4Reader {
    PeRuntime& rt;
    uint64_t addr;
    uint8_t byte() {
        uint8_t v = (uint8_t)rt.cpu.read_int(addr, 1);
        addr += 1;
        return v;
    }
    uint32_t rva() {
        uint32_t v = rd_u32(rt.cpu, addr);
        addr += 4;
        return v;
    }
    uint32_t uint() {
        uint32_t first = byte();
        if (!(first & 1)) return first >> 1;
        if ((first & 3) == 1) return (first >> 2) | (byte() << 6);
        if ((first & 7) == 3)
            return (first >> 3) | (byte() << 5) | (byte() << 13);
        if ((first & 15) == 7)
            return (first >> 4) | (byte() << 4) | (byte() << 12) |
                   (byte() << 20);
        // 01111 tag: 5-byte form for full 32-bit values
        return (first >> 5) | (byte() << 3) | (byte() << 11) |
               (byte() << 19) | (byte() << 27);
    }
};

struct Fh4UnwindEntry {
    int kind = 0;
    uint32_t prev_delta = 0, handler_rva = 0, object_offset = 0;
};
struct Fh4CatchEntry {
    int header = 0;
    uint32_t adjectives = 0, disp_type = 0, disp_catch_obj = 0,
             disp_handler = 0;
    std::vector<uint32_t> ret_addrs;
};
struct Fh4TryBlock {
    int32_t try_low = 0, try_high = 0, catch_level = 0;
    std::vector<Fh4CatchEntry> handlers;
};
struct CxxFuncInfo4 {
    int header = 0;
    uint32_t bbt_flags = 0;
    std::vector<Fh4UnwindEntry> unwind_map;
    std::vector<Fh4TryBlock> try_blocks;
    std::vector<std::pair<uint32_t, int32_t>> ip_map;
    std::optional<uint32_t> frame_offset;
    int32_t state_for_ip(int64_t ip_offset) const {
        int32_t state = -1;
        for (auto& [ip, st] : ip_map) {
            if (ip_offset >= (int64_t)ip) state = st;
            else break;
        }
        return state;
    }
};

Fh4UnwindEntry fh4_read_unwind_entry(Fh4Reader& mr) {
    uint32_t packed = mr.uint();
    Fh4UnwindEntry entry;
    entry.kind = packed & 3;
    entry.prev_delta = packed >> 2;
    if (entry.kind == kFh4UnwindDtorObj ||
        entry.kind == kFh4UnwindDtorPtr ||
        entry.kind == kFh4UnwindFrame)
        entry.handler_rva = mr.rva();
    if (entry.kind == kFh4UnwindDtorObj ||
        entry.kind == kFh4UnwindDtorPtr)
        entry.object_offset = mr.uint();
    return entry;
}

std::vector<Fh4CatchEntry> fh4_read_catch_blocks(
    PeRuntime& rt, uint64_t addr, uint32_t func_begin_rva) {
    Fh4Reader mr{rt, addr};
    std::vector<Fh4CatchEntry> handlers;
    uint32_t count = mr.uint();
    for (uint32_t i = 0; i < count; ++i) {
        Fh4CatchEntry entry;
        entry.header = mr.byte();
        if (entry.header & 0x01)  // adjectives follow
            entry.adjectives = mr.uint();
        if (entry.header & 0x02)  // type descriptor RVA
            entry.disp_type = mr.rva();
        if (entry.header & 0x04)  // catch object offset
            entry.disp_catch_obj = mr.uint();
        entry.disp_handler = mr.rva();  // catch funclet RVA
        int cont = (entry.header >> 4) & 3;  // continuation addrs
        for (int j = 0; j < (cont < 3 ? cont : 0); ++j) {
            if (entry.header & 0x08)  // separated: plain RVA
                entry.ret_addrs.push_back(mr.rva());
            else  // func-relative offset
                entry.ret_addrs.push_back(func_begin_rva + mr.uint());
        }
        handlers.push_back(std::move(entry));
    }
    return handlers;
}

uint32_t fh4_separated_ip_map(PeRuntime& rt, uint64_t addr,
                              uint32_t func_begin_rva) {
    // separated code: list of {function RVA, IP-map RVA} pairs
    // terminated by a zero function RVA
    for (int i = 0; i < 4096; ++i) {
        uint32_t func_rva = rd_u32(rt.cpu, addr + i * 8);
        if (!func_rva) return 0;
        if (func_rva == func_begin_rva)
            return rd_u32(rt.cpu, addr + i * 8 + 4);
    }
    return 0;
}

CxxFuncInfo4 parse_cxx_func_info4(PeRuntime& rt, uint64_t addr,
                                  uint32_t func_begin_rva) {
    uint64_t base = rt.load_base;
    Fh4Reader r{rt, addr};
    CxxFuncInfo4 info;
    info.header = r.byte();
    info.bbt_flags = (info.header & kFh4Bbt) ? r.uint() : 0;
    if (info.header & kFh4UnwindMap) {
        Fh4Reader mr{rt, base + r.rva()};
        uint32_t count = mr.uint();
        for (uint32_t i = 0; i < count; ++i)
            info.unwind_map.push_back(fh4_read_unwind_entry(mr));
    }
    if (info.header & kFh4TryblockMap) {
        Fh4Reader mr{rt, base + r.rva()};
        uint32_t count = mr.uint();
        for (uint32_t i = 0; i < count; ++i) {
            Fh4TryBlock tb;
            tb.try_low = (int32_t)mr.uint();
            tb.try_high = (int32_t)mr.uint();
            tb.catch_level = (int32_t)mr.uint() - 1;
            tb.handlers = fh4_read_catch_blocks(rt, base + mr.rva(),
                                                func_begin_rva);
            info.try_blocks.push_back(std::move(tb));
        }
    }
    uint32_t ip_map_rva = r.rva();
    if (info.header & kFh4IsSeparated)
        ip_map_rva =
            fh4_separated_ip_map(rt, base + ip_map_rva, func_begin_rva);
    if (ip_map_rva) {
        Fh4Reader mr{rt, base + ip_map_rva};
        uint32_t count = mr.uint();
        for (uint32_t i = 0; i < count; ++i) {
            uint32_t ip = mr.uint();
            int32_t state = (int32_t)mr.uint() - 1;
            info.ip_map.push_back({ip, state});
        }
    }
    // catch funclets: offset of the parent establisher slot
    if (info.header & kFh4IsCatch) info.frame_offset = r.uint();
    return info;
}
}  // namespace

uint32_t PeRuntime::cxx_frame_handler4(X86& c) {
    uint64_t rec_addr = c.arg(0), establisher = c.arg(1),
             dc_addr = c.arg(3);
    uint32_t code = rd_u32(cpu, rec_addr);
    uint32_t flags = rd_u32(cpu, rec_addr + 4);
    uint64_t control_pc = cpu.read_int(dc_addr, 8);
    uint64_t handler_data = cpu.read_int(dc_addr + 0x38, 8);
    uint64_t base = load_base;
    uint64_t func_entry_addr = cpu.read_int(dc_addr + 0x10, 8);
    uint32_t func_begin_rva =
        func_entry_addr ? rd_u32(cpu, func_entry_addr) : 0;
    establisher = effective_establisher(establisher);
    CxxFuncInfo4 info =
        parse_cxx_func_info4(*this, handler_data, func_begin_rva);
    if ((info.header & kFh4IsCatch) && info.frame_offset) {
        // nested exception inside a catch funclet: the parent
        // establisher is stored in the funclet frame
        try {
            uint64_t parent =
                cpu.read_int(establisher + *info.frame_offset, 8);
            if (parent) establisher = parent;
        } catch (...) {
        }
    }
    int32_t state = info.state_for_ip(
        (int64_t)(control_pc - base - func_begin_rva));

    auto local_unwind_actions = [&](int32_t from_state,
                                    int32_t to_state) {
        std::vector<std::function<void(PeRuntime&)>> actions;
        for (int32_t st = from_state; st > to_state; --st) {
            if (st < 0 || st >= (int32_t)info.unwind_map.size())
                continue;
            Fh4UnwindEntry entry = info.unwind_map[st];
            if (entry.kind == kFh4UnwindNoHandler ||
                !entry.handler_rva)
                continue;
            actions.push_back(
                [entry, establisher, base](PeRuntime& rt) {
                    uint64_t handler = base + entry.handler_rva;
                    if (entry.kind == kFh4UnwindFrame) {
                        rt.call_funclet(handler, {0, establisher},
                                        establisher);
                    } else if (entry.kind == kFh4UnwindDtorPtr) {
                        uint64_t obj = rt.cpu.read_int(
                            establisher + entry.object_offset, 8);
                        if (obj)
                            rt.call_guest(handler, {obj, establisher});
                    } else {  // DTOR_OBJ: this = frame+off
                        rt.call_guest(
                            handler,
                            {establisher + entry.object_offset,
                             establisher});
                    }
                });
        }
        return actions;
    };

    if (flags & (seh::kUnwinding | seh::kExitUnwind)) {
        for (auto& action : local_unwind_actions(state, -1))
            action(*this);
        return seh::kContinueSearch;
    }

    if (code != seh::kCppExceptionCode && (info.header & kFh4Ehs)) {
        // /EHs: only C++ exceptions are caught here
        return seh::kContinueSearch;
    }
    uint64_t obj_addr = cpu.read_int(rec_addr + 32 + 8, 8);
    uint64_t throw_info_addr = cpu.read_int(rec_addr + 32 + 16, 8);
    std::optional<ThrowInfo> throw_info;
    if (code == seh::kCppExceptionCode && throw_info_addr)
        throw_info = parse_throw_info(*this, throw_info_addr);

    for (auto& tb : info.try_blocks) {
        if (!(tb.try_low <= state && state <= tb.try_high)) continue;
        for (auto& handler : tb.handlers) {
            uint32_t adjectives = handler.adjectives;
            bool is_ellipsis = (adjectives & 0x40) ||
                               handler.disp_type == 0;
            std::optional<Catchable> matched;
            if (throw_info) {
                if (is_ellipsis) {
                    if (!throw_info->catchables.empty())
                        matched = throw_info->catchables[0];
                } else {
                    std::optional<std::string> catch_name =
                        type_name(*this, base + handler.disp_type);
                    for (auto& catchable : throw_info->catchables) {
                        if (catchable.type_name == catch_name) {
                            matched = catchable;
                            break;
                        }
                    }
                }
            } else if (!is_ellipsis) {
                continue;  // /EHa: only catch(...)
            }
            if (!matched && !is_ellipsis) continue;
            std::optional<seh::Frame> signal_frame = dispatch_frame_;
            seh::ExecuteHandlerSignal target;
            target.pending =
                local_unwind_actions(state, tb.catch_level);
            uint64_t catch_slot =
                establisher + handler.disp_catch_obj;
            bool is_reference = adjectives & 0x08;
            int frame_level = signal_frame ? signal_frame->level : 0;
            Fh4CatchEntry handler_copy = handler;
            target.pending.push_back(
                [matched, handler_copy, catch_slot, obj_addr,
                 is_reference, is_ellipsis, throw_info_addr,
                 frame_level, establisher, base](PeRuntime& rt) {
                    if (matched && !is_ellipsis)
                        copy_exception_object(rt, catch_slot, obj_addr,
                                              *matched, is_reference);
                    rt.cxx_exception_stack_.push_back(
                        {obj_addr, throw_info_addr,
                         (uint64_t)(int64_t)frame_level});
                    uint64_t resume = rt.call_funclet(
                        base + handler_copy.disp_handler,
                        {0, establisher}, establisher);
                    // continuation: the funclet return value wins
                    // when it is a plausible image address;
                    // otherwise the recorded continuation address
                    // (ret_addrs) is used
                    if (!(base <= resume &&
                          resume < base + 0x10000000) &&
                        !handler_copy.ret_addrs.empty())
                        resume = base + handler_copy.ret_addrs[0];
                    rt.cxx_resume_addr_ = resume;
                });
            target.frame_index =
                signal_frame ? signal_frame->index : -1;
            target.target_rip = 0;
            if (signal_frame)
                std::memcpy(target.regs, signal_frame->regs,
                            sizeof(target.regs));
            else
                std::memcpy(target.regs, c.reg, sizeof(target.regs));
            target.rsp = establisher;
            auto lvl = stack_level(establisher);
            target.level = lvl ? *lvl
                               : (signal_frame ? signal_frame->level
                                               : -1);
            throw target;
        }
    }
    return seh::kContinueSearch;
}

// ---- exception-related import stubs (pe_runtime.py) ----
std::pair<seh::Context, uint64_t> PeRuntime::caller_context(X86& c) {
    uint64_t rsp = c.reg[4];
    uint64_t ret = cpu.read_int(rsp, 8);
    seh::Context ctx;
    std::memcpy(ctx.regs, c.reg, sizeof(ctx.regs));
    ctx.regs[4] = rsp + 8;
    ctx.rip = ret;
    ctx.rsp = rsp + 8;
    for (int i = 0; i < 16; ++i) {
        ctx.xmm[i][0] = c.ymm[i].w[0];
        ctx.xmm[i][1] = c.ymm[i].w[1];
    }
    return {ctx, ret};
}

void PeRuntime::raise_exception_stub(X86& c) {
    uint32_t code = (uint32_t)c.arg(0), flags = (uint32_t)c.arg(1);
    uint64_t nparams = c.arg(2), params_ptr = c.arg(3);
    seh::GuestExceptionSignal signal;
    signal.code = code;
    signal.flags = flags;
    for (uint64_t i = 0; i < std::min<uint64_t>(nparams, 15); ++i)
        signal.params.push_back(cpu.read_int(params_ptr + 8 * i, 8));
    auto [context, ret] = caller_context(c);
    signal.address = ret;
    signal.context = context;
    signal.fault_context = context;
    throw signal;
}

void PeRuntime::cxx_throw_exception_stub(X86& c) {
    uint64_t obj = c.arg(0), throw_info = c.arg(1);
    if (!obj && !throw_info) {
        if (cxx_exception_stack_.empty())
            throw GuestExit(0);  // rethrow with no active exception
        obj = cxx_exception_stack_.back()[0];
        throw_info = cxx_exception_stack_.back()[1];
    }
    auto [context, ret] = caller_context(c);
    seh::GuestExceptionSignal signal;
    signal.code = seh::kCppExceptionCode;
    signal.flags = seh::kNoncontinuable;
    signal.address = ret;
    signal.params = {0x19930520, obj, throw_info, load_base};
    signal.context = context;
    signal.fault_context = context;
    throw signal;
}

void PeRuntime::rtl_capture_context(X86& c) {
    auto [context, ret] = caller_context(c);
    seh::Frame frame;
    frame.index = 0;
    frame.rip = ret;
    frame.rsp = context.rsp;
    std::memcpy(frame.regs, context.regs, sizeof(frame.regs));
    frame.establisher = context.rsp;
    frame.level = 0;
    frame.xmm = context.xmm;
    uint64_t addr = dispatcher.write_context(frame);
    auto bytes = cpu.read(addr, 0x4D0);
    cpu.write(c.arg(0), bytes.data(), bytes.size());
}

uint64_t PeRuntime::rtl_lookup_function_entry(X86& c) {
    const seh::RuntimeFunction* fn =
        dispatcher.lookup_function(c.arg(0));
    if (!fn) return 0;
    if (c.arg(1)) cpu.write_raw_int(c.arg(1), load_base, 8);
    uint64_t addr = alloc(12, 16);
    uint32_t fields[3] = {fn->begin_rva, fn->end_rva, fn->unwind_rva};
    cpu.write(addr, (const uint8_t*)fields, 12);
    return addr;
}

uint64_t PeRuntime::rtl_virtual_unwind(X86& c) {
    // (HandlerType, ImageBase, ControlPc, FunctionEntry,
    //  ContextRecord, HandlerData*, EstablisherFrame*,
    //  ContextPointers)
    uint64_t control_pc = c.arg(2), ctx_addr = c.arg(4);
    auto [regs, rip] = dispatcher.read_context(ctx_addr);
    (void)rip;
    seh::ExceptionDispatcher::VirtualUnwind vu =
        dispatcher.virtual_unwind(control_pc, regs[4], regs.data());
    seh::Frame frame;
    frame.index = 0;
    frame.rip = vu.caller_rip;
    frame.rsp = vu.caller_rsp;
    std::memcpy(frame.regs, vu.caller_regs, sizeof(frame.regs));
    frame.regs[4] = vu.caller_rsp;
    frame.establisher = vu.establisher;
    frame.level = 0;
    frame.xmm = vu.caller_xmm;
    uint64_t addr = dispatcher.write_context(frame);
    auto bytes = cpu.read(addr, 0x4D0);
    cpu.write(ctx_addr, bytes.data(), bytes.size());
    if (c.arg(5) && vu.unwind)
        cpu.write_raw_int(c.arg(5),
                          vu.unwind->handler_data_rva
                              ? load_base + vu.unwind->handler_data_rva
                              : 0,
                          8);
    if (c.arg(6)) cpu.write_raw_int(c.arg(6), vu.establisher, 8);
    return (vu.unwind && vu.unwind->handler_rva)
               ? load_base + vu.unwind->handler_rva
               : 0;
}

void PeRuntime::rtl_unwind_ex(X86& c) {
    // (TargetFrame, TargetIp, ExceptionRecord, ReturnValue,
    //  ContextRecord, HistoryTable)
    uint64_t target_frame = c.arg(0), target_ip = c.arg(1);
    uint64_t return_value = c.arg(3);
    if (dispatch_signal_) {
        seh::ExecuteHandlerSignal target;
        target.frame_index = -1;
        target.level = -1;
        std::memcpy(target.regs, c.reg, sizeof(target.regs));
        for (auto& frame : dispatch_signal_->frames) {
            if (frame.establisher == target_frame) {
                target.frame_index = frame.index;
                target.level = frame.level;
                std::memcpy(target.regs, frame.regs,
                            sizeof(target.regs));
                break;
            }
        }
        target.target_rip = target_ip;
        target.rsp = target_frame;
        target.rax = return_value;
        throw target;
    }
    // direct unwind from guest code: run intermediate handlers
    auto [context, ret] = caller_context(c);
    seh::GuestExceptionSignal signal;
    signal.code = 0;
    signal.flags = seh::kUnwinding;
    signal.address = ret;
    signal.context = context;
    signal.fault_context = context;
    dispatcher.build_frames(signal, context, depth_, kHaltAddr);
    seh::ExecuteHandlerSignal target;
    target.frame_index = (int)signal.frames.size() - 1;
    std::memcpy(target.regs, c.reg, sizeof(target.regs));
    for (auto& frame : signal.frames) {
        if (frame.establisher == target_frame) {
            target.frame_index = frame.index;
            std::memcpy(target.regs, frame.regs, sizeof(target.regs));
            break;
        }
    }
    target.target_rip = target_ip;
    target.rsp = target_frame;
    target.rax = return_value;
    target.level = -1;
    dispatcher.unwind_to_target(signal, target);
    throw target;
}

// ---- printf-family formatting over guest args (mirrors format_guest) ----
std::string PeRuntime::format_guest(const std::string& fmt, X86& c, int first) {
    return format_guest_impl(fmt, [&c](int i) { return c.arg(i); }, first);
}
std::string PeRuntime::format_guest_va(const std::string& fmt,
                                       uint64_t va_list) {
    return format_guest_impl(
        fmt, [this, va_list](int i) {
            return cpu.read_raw_int(va_list + i * 8, 8);
        }, 0);
}
std::string PeRuntime::format_guest_impl(
    const std::string& fmt, const std::function<uint64_t(int)>& arg,
    int first) {
    std::string out;
    int argi = first;
    for (size_t i = 0; i < fmt.size();) {
        if (fmt[i] != '%') { out += fmt[i++]; continue; }
        size_t j = i + 1;
        std::string spec = "%";
        while (j < fmt.size() && std::string("-+ #0").find(fmt[j]) != std::string::npos)
            spec += fmt[j++];
        while (j < fmt.size() && isdigit((unsigned char)fmt[j])) spec += fmt[j++];
        if (j < fmt.size() && fmt[j] == '.') {
            spec += fmt[j++];
            while (j < fmt.size() && isdigit((unsigned char)fmt[j])) spec += fmt[j++];
        }
        std::string length;
        while (j < fmt.size() && std::string("hlzjtL").find(fmt[j]) != std::string::npos)
            length += fmt[j++];
        if (j >= fmt.size()) break;
        char conv = fmt[j++];
        if (conv == '%') { out += '%'; i = j; continue; }
        uint64_t bits = arg(argi++);
        char buf[512];
        bool ll = length.find("ll") != std::string::npos || length == "z";
        if (conv == 'd' || conv == 'i') {
            std::string s = spec + (ll ? "lld" : "d");
            if (ll) snprintf(buf, sizeof(buf), s.c_str(), (long long)bits);
            else snprintf(buf, sizeof(buf), s.c_str(), s32(bits));
            out += buf;
        } else if (conv == 'u' || conv == 'x' || conv == 'X' || conv == 'o') {
            std::string s = spec + (ll ? "ll" : "") + conv;
            if (ll) snprintf(buf, sizeof(buf), s.c_str(), (unsigned long long)bits);
            else snprintf(buf, sizeof(buf), s.c_str(), (unsigned)(bits & 0xFFFFFFFFull));
            out += buf;
        } else if (std::string("feEgGaA").find(conv) != std::string::npos) {
            std::string s = spec + conv;
            snprintf(buf, sizeof(buf), s.c_str(), f64bits(bits));
            out += buf;
        } else if (conv == 'c') {
            out += (char)(bits & 0xFF);
        } else if (conv == 's') {
            out += length.find('l') != std::string::npos ? wcstr(bits) : cstr(bits);
        } else if (conv == 'p') {
            snprintf(buf, sizeof(buf), "%016llx", (unsigned long long)bits);
            out += buf;
        } else if (conv == 'n') {
            if (bits) cpu.write_raw_int(bits, out.size(), 4);
        } else {
            out += '%'; out += conv;
        }
        i = j;
    }
    return out;
}

// ---- PE parsing / loading ----
namespace {
struct Section { uint32_t vsize, va, raw_size, raw_ptr, chars; };
struct Import { std::string dll, name; int ordinal; uint32_t iat_rva; };
uint16_t rd16(const std::vector<uint8_t>& d, size_t o) {
    return d[o] | (d[o + 1] << 8);
}
uint32_t rd32(const std::vector<uint8_t>& d, size_t o) {
    return rd16(d, o) | ((uint32_t)rd16(d, o + 2) << 16);
}
uint64_t rd64(const std::vector<uint8_t>& d, size_t o) {
    return rd32(d, o) | ((uint64_t)rd32(d, o + 4) << 32);
}
}  // namespace

PeReport PeRuntime::load_pe(const std::vector<uint8_t>& data,
                            std::optional<uint64_t> base_opt, bool run_entry) {
    loaded_ = true;  // Python: self.pe set before import resolution
    import_slots_.clear();
    if (data.size() < 0x40 || data[0] != 'M' || data[1] != 'Z')
        throw std::runtime_error("not a PE (no MZ)");
    size_t pe_off = rd32(data, 0x3C);
    if (pe_off + 24 > data.size() || std::memcmp(&data[pe_off], "PE\0\0", 4))
        throw std::runtime_error("not a PE (no PE signature)");
    PeReport rep;
    rep.machine = rd16(data, pe_off + 4);
    int nsect = rd16(data, pe_off + 6);
    size_t opt = pe_off + 24;
    uint16_t opt_magic = rd16(data, opt);
    rep.is_64 = opt_magic == 0x20B;
    if (!rep.is_64) throw std::runtime_error("PE32 (32-bit) guest not supported");
    uint32_t entry_rva = rd32(data, opt + 16);
    uint64_t image_base = rd64(data, opt + 24);
    uint32_t size_image = rd32(data, opt + 56);
    size_t dirs = opt + 112;
    auto dir = [&](int i) {
        return std::pair<uint32_t, uint32_t>{rd32(data, dirs + 8 * i),
                                             rd32(data, dirs + 8 * i + 4)};
    };
    std::vector<Section> sects;
    size_t sect_off = opt + rd16(data, pe_off + 20);
    for (int i = 0; i < nsect; ++i) {
        size_t o = sect_off + 40 * i;
        sects.push_back({rd32(data, o + 8), rd32(data, o + 12),
                         rd32(data, o + 16), rd32(data, o + 20),
                         rd32(data, o + 36)});
    }
    auto rva_off = [&](uint32_t rva) -> size_t {
        for (auto& s : sects) {
            uint32_t span = std::max(s.vsize, s.raw_size);
            if (rva >= s.va && rva < s.va + span)
                return s.raw_ptr + (rva - s.va);
        }
        if (rva < 0x1000) return rva;
        throw std::runtime_error("RVA not in any section");
    };
    auto cstr_rva = [&](uint32_t rva) {
        size_t o = rva_off(rva);
        size_t e = o;
        while (e < data.size() && data[e]) ++e;
        return std::string((const char*)&data[o], e - o);
    };
    load_base = base_opt.value_or(image_base);
    rep.load_base = load_base;
    rep.entry = load_base + entry_rva;
    // map image
    std::vector<uint8_t> image(size_image, 0);
    size_t hdr = std::min<size_t>(data.size(), 0x1000);
    std::memcpy(image.data(), data.data(), hdr);
    for (auto& s : sects) {
        size_t n = std::min<size_t>(s.raw_size,
                                    data.size() > s.raw_ptr ? data.size() - s.raw_ptr : 0);
        if (s.va + n <= image.size())
            std::memcpy(&image[s.va], &data[s.raw_ptr], n);
    }
    // relocations
    int64_t delta = (int64_t)(load_base - image_base);
    auto [rel_rva, rel_size] = dir(5);
    if (delta && rel_rva) {
        size_t o = rva_off(rel_rva), end = o + rel_size;
        while (o + 8 <= end) {
            uint32_t page_rva = rd32(data, o), block = rd32(data, o + 4);
            if (block < 8) break;
            for (size_t k = o + 8; k + 2 <= o + block; k += 2) {
                uint16_t e = rd16(data, k);
                int type = e >> 12, off = e & 0xFFF;
                uint32_t at = page_rva + off;
                if (type == 10) {  // DIR64
                    uint64_t v;
                    std::memcpy(&v, &image[at], 8);
                    v += delta;
                    std::memcpy(&image[at], &v, 8);
                    rep.relocations_applied++;
                } else if (type == 3) {  // HIGHLOW
                    uint32_t v;
                    std::memcpy(&v, &image[at], 4);
                    v += (uint32_t)delta;
                    std::memcpy(&image[at], &v, 4);
                    rep.relocations_applied++;
                } else if (type != 0) {
                    throw std::runtime_error("unsupported relocation type");
                }
            }
            o += block;
        }
    }
    cpu.map_region(load_base, image.data(), image.size(), "rwx");
    // exports
    auto [exp_rva, exp_size] = dir(0);
    if (exp_rva) {
        size_t o = rva_off(exp_rva);
        uint32_t nfunc = rd32(data, o + 20), nname = rd32(data, o + 24);
        uint32_t funcs = rd32(data, o + 28), names = rd32(data, o + 32),
                 ords = rd32(data, o + 36);
        for (uint32_t i = 0; i < nname; ++i) {
            std::string nm = cstr_rva(rd32(data, rva_off(names) + 4 * i));
            uint16_t ord = rd16(data, rva_off(ords) + 2 * i);
            if (ord < nfunc)
                exports[nm] = load_base + rd32(data, rva_off(funcs) + 4 * ord);
        }
    }
    for (auto& kv : exports) rep.exports.push_back(kv.first);
    std::sort(rep.exports.begin(), rep.exports.end());
    // imports
    std::set<std::string> dlls;
    auto resolve_imports = [&](uint32_t desc_rva, bool delay) {
        if (!desc_rva) return;
        size_t desc = rva_off(desc_rva);
        while (true) {
            uint32_t name_rva, iat_rva, int_rva;
            uint32_t attrs = 0;
            if (delay) {
                attrs = rd32(data, desc);
                name_rva = rd32(data, desc + 4);
                iat_rva = rd32(data, desc + 12);
                int_rva = rd32(data, desc + 16);
                if (!name_rva && !iat_rva) break;
            } else {
                int_rva = rd32(data, desc);
                name_rva = rd32(data, desc + 12);
                iat_rva = rd32(data, desc + 16);
                if (!name_rva && !iat_rva) break;
                if (!int_rva) int_rva = iat_rva;
            }
            uint64_t vbase = delay && !(attrs & 1) ? image_base : 0;
            std::string dll = cstr_rva(name_rva);
            dlls.insert(dll);
            for (int i = 0;; ++i) {
                uint64_t val = rd64(data, rva_off((uint32_t)(int_rva - vbase)) + 8 * i);
                if (!val) break;
                std::string nm;
                int ordinal = -1;
                if (val & (1ull << 63)) ordinal = (int)(val & 0xFFFF);
                else nm = cstr_rva((uint32_t)(val - vbase) + 2);
                uint64_t stub = import_stub(dll, nm, ordinal);
                uint64_t iat_addr = load_base + (iat_rva - vbase) + 8 * i;
                cpu.write_raw_int(iat_addr, stub, 8);
                if (!delay)  // register_import patches these slots
                    import_slots_.push_back({dll, nm, ordinal, iat_addr});
                rep.imports++;
            }
            desc += delay ? 32 : 20;
        }
    };
    resolve_imports(dir(1).first, false);
    resolve_imports(dir(13).first, true);
    rep.import_dlls.assign(dlls.begin(), dlls.end());
    rep.missing_imports = missing_imports;
    // security cookie
    auto [lc_rva, lc_size] = dir(10);
    if (lc_rva && lc_size >= 96) {
        size_t o = rva_off(lc_rva);
        uint64_t cookie_ptr = rd64(data, o + 88);
        if (cookie_ptr) {
            uint64_t addr = cookie_ptr - image_base + load_base;
            uint64_t cur = cpu.read_raw_int(addr, 8);
            if (cur == 0 || cur == 0x2B992DDFA232ull)
                cpu.write_raw_int(addr, (0x9E3779B97F4A7C15ull ^ load_base) & 0x0000FFFFFFFFFFFFull, 8);
        }
    }
    auto [exc_rva, exc_size] = dir(3);
    // .pdata for SEH/C++ exception dispatch (dispatcher.load_pdata)
    rep.exception_entries = dispatcher.load_pdata(exc_rva, exc_size);
    // TLS template setup (mirrors pe_runtime._setup_tls): allocate
    // a TLS index, copy the TLS template into a heap block, publish
    // it in the TEB TLS slots and the _tls_index cell.  Without
    // this the guest's __dyn_tls_init FlsAlloc takes index 0 and
    // the guest TLS block aliases .data statics (measured with
    // Flinch: TLS+0xe0 landed on the CRT's pfnFlsSetValue cell and
    // the all-operators render faulted reading it as a callback
    // array).
    {
        auto [tls_dir_rva, tls_dir_size] = dir(9);
        if (tls_dir_rva && tls_dir_size >= 40) {
            size_t o = rva_off(tls_dir_rva);
            uint64_t start_va = rd64(data, o), end_va = rd64(data, o + 8);
            uint64_t index_va = rd64(data, o + 16);
            uint32_t zero_fill = rd32(data, o + 32);
            uint64_t index = tls_next_++;
            uint64_t start = start_va - image_base + load_base;
            uint64_t size = (end_va > start_va ? end_va - start_va : 0) +
                            zero_fill;
            uint64_t block = alloc(std::max<uint64_t>(size, 8));
            if (end_va > start_va) {
                auto bytes = cpu.read(start, end_va - start_va);
                cpu.write(block, bytes.data(), bytes.size());
            }
            tls_template_block_ = block;
            if (index < 64)
                cpu.write_raw_int(tls_slots_ + 8 * index, block, 8);
            tls_[index] = block;
            if (index_va)
                cpu.write_raw_int(index_va - image_base + load_base,
                                  (uint32_t)index, 4);
            rep.tls_index = (int)index;
        }
    }
    // TLS callbacks
    std::vector<uint64_t> callbacks;
    auto [tls_rva, tls_size] = dir(9);
    if (tls_rva && tls_size >= 40) {
        size_t o = rva_off(tls_rva);
        uint64_t cb_va = rd64(data, o + 24);
        if (cb_va) {
            uint64_t addr = cb_va - image_base + load_base;
            for (int i = 0; i < 64; ++i) {
                uint64_t cb = cpu.read_raw_int(addr + 8 * i, 8);
                if (!cb) break;
                callbacks.push_back(cb >= image_base ? cb - image_base + load_base : cb);
            }
        }
    }
    rep.tls_callbacks = (int)callbacks.size();
    if (run_entry) {
        for (uint64_t cb : callbacks) call_guest(cb, {load_base, 1, 0});
        if (entry_rva) call_guest(load_base + entry_rva, {load_base, 1, 0});
    }
    return rep;
}
uint64_t PeRuntime::import_stub(const std::string& dll, const std::string& name,
                                int ordinal) {
    std::string label = dll + "!" + (name.empty() ? "#" + std::to_string(ordinal) : name);
    X86::HostFn impl;
    auto it = stubs_.find(name);
    if (it == stubs_.end() && !name.empty() && name[0] == '_')
        it = stubs_.find(name.substr(1));
    if (it == stubs_.end()) {
        missing_imports.push_back(label);
        bool strict = strict_imports;
        impl = [this, label, strict](X86& c, bool& has) -> int64_t {
            import_calls.push_back(label);
            if (strict) throw std::runtime_error("unimplemented import " + label);
            has = true;
            return 0;
        };
    } else {
        X86::HostFn base = it->second;
        impl = [this, label, base](X86& c, bool& has) -> int64_t {
            import_calls.push_back(label);
            return base(c, has);
        };
    }
    return register_host(label, impl);
}

// ---- Emulated OpenCL device (port of ../gpu_device.py) ----
// See pe_pf.h / editor/docs/AE_GPU_KERNEL_PATH.md.  This is not a
// real GPU: kernel registration is intercepted at the cl* C
// import boundary and dispatch executes the documented OpenCL-C
// subset synchronously on the host CPU.  Semantics mirror the
// Python reference, including float32 rounding after each float
// operation and C truncation for integer division.
namespace gpu_impl {

constexpr uint64_t kMaxWorkItems = 4000000;
constexpr int64_t kMaxLoopIterations = 1000000;
constexpr uint64_t kTokenBase = 0x00007F6000000000ull;

// SHA-256 (FIPS 180-4) for the registered-kernel source hash in
// the device report, matching Python hashlib.sha256.
std::string sha256_hex(const std::string& input) {
    static const uint32_t k[64] = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b,
        0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
        0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7,
        0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
        0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152,
        0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
        0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
        0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819,
        0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
        0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f,
        0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
        0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                     0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    std::vector<uint8_t> msg(input.begin(), input.end());
    uint64_t bit_len = (uint64_t)input.size() * 8;
    msg.push_back(0x80);
    while (msg.size() % 64 != 56) msg.push_back(0);
    for (int i = 7; i >= 0; --i) msg.push_back((uint8_t)(bit_len >> (8 * i)));
    auto rotr = [](uint32_t x, int n) { return (x >> n) | (x << (32 - n)); };
    for (size_t off = 0; off < msg.size(); off += 64) {
        uint32_t w[64];
        for (int i = 0; i < 16; ++i)
            w[i] = ((uint32_t)msg[off + 4 * i] << 24) |
                   ((uint32_t)msg[off + 4 * i + 1] << 16) |
                   ((uint32_t)msg[off + 4 * i + 2] << 8) |
                   (uint32_t)msg[off + 4 * i + 3];
        for (int i = 16; i < 64; ++i) {
            uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^
                          (w[i - 15] >> 3);
            uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^
                          (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4],
                 f = h[5], g = h[6], hh = h[7];
        for (int i = 0; i < 64; ++i) {
            uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
            uint32_t ch = (e & f) ^ (~e & g);
            uint32_t t1 = hh + s1 + ch + k[i] + w[i];
            uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
            uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            uint32_t t2 = s0 + maj;
            hh = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d;
        h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    char buf[65];
    for (int i = 0; i < 8; ++i)
        std::snprintf(buf + 8 * i, 9, "%08x", h[i]);
    return std::string(buf, 64);
}

// ------------------------------------------------------------- values
// A value is (kind, data) as in gpu_device.py: int/uint/float/
// float2/float3/float4/bool, plus boolvec (vector compare lanes).
enum class VKind { Int, UInt, Float, Float2, Float3, Float4, Bool, BoolVec };
struct Value {
    VKind kind = VKind::Int;
    int64_t i = 0;        // Int/UInt (already wrapped as Python)
    double f = 0;         // Float (float32-rounded)
    std::array<float, 4> v{0, 0, 0, 0};
    int vlen = 0;         // vector / boolvec lane count
    bool b = false;       // Bool
    std::array<int, 4> bv{0, 0, 0, 0};
};
bool is_vec(VKind k) {
    return k == VKind::Float2 || k == VKind::Float3 || k == VKind::Float4;
}
int vec_len(VKind k) {
    return k == VKind::Float2 ? 2 : k == VKind::Float3 ? 3 : 4;
}
std::string kind_name(VKind k) {
    switch (k) {
        case VKind::Int: return "int";
        case VKind::UInt: return "uint";
        case VKind::Float: return "float";
        case VKind::Float2: return "float2";
        case VKind::Float3: return "float3";
        case VKind::Float4: return "float4";
        case VKind::Bool: return "bool";
        case VKind::BoolVec: return "boolvec";
    }
    return "?";
}
double f32(double v) {
    if (std::isnan(v)) return v;
    if (v > 3.4028234663852886e38) return INFINITY;
    if (v < -3.4028234663852886e38) return -INFINITY;
    return (double)(float)v;
}
int64_t wrap_u32(uint32_t u, bool is_uint) {
    if (is_uint) return (int64_t)u;
    return u >> 31 ? (int64_t)u - (int64_t)(1ull << 32) : (int64_t)u;
}
int64_t wrap_int128(__int128 v, bool is_uint) {
    return wrap_u32((uint32_t)(uint64_t)(v & 0xFFFFFFFF), is_uint);
}
double scalar_double(const Value& v) {
    if (is_vec(v.kind) || v.kind == VKind::BoolVec)
        throw KernelExecutionError("vector " + kind_name(v.kind) +
                                   " used as scalar");
    if (v.kind == VKind::Float) return v.f;
    if (v.kind == VKind::Bool) return v.b ? 1.0 : 0.0;
    return (double)v.i;
}
bool scalar_truthy(const Value& v) {
    if (v.kind == VKind::Bool) return v.b;
    return scalar_double(v) != 0.0;  // NaN is truthy, as in Python
}
Value make_int(int64_t i) { Value v; v.kind = VKind::Int; v.i = i; return v; }
Value make_uint(int64_t i) { Value v; v.kind = VKind::UInt; v.i = i; return v; }
Value make_float(double f) { Value v; v.kind = VKind::Float; v.f = f; return v; }
Value make_bool(bool b) { Value v; v.kind = VKind::Bool; v.b = b; return v; }
Value make_vec(VKind k, const std::vector<double>& lanes) {
    Value v;
    v.kind = k;
    v.vlen = (int)lanes.size();
    for (size_t i = 0; i < lanes.size() && i < 4; ++i)
        v.v[i] = (float)lanes[i];
    return v;
}
struct Broadcast {
    std::optional<VKind> vec_kind;
    std::vector<double> la, lb;
};
Broadcast broadcast(const Value& a, const Value& b) {
    Broadcast r;
    auto lanes = [](const Value& v) {
        std::vector<double> out;
        if (is_vec(v.kind))
            for (int i = 0; i < v.vlen; ++i) out.push_back(v.v[i]);
        else
            out.push_back(scalar_double(v));
        return out;
    };
    if (is_vec(a.kind) && is_vec(b.kind)) {
        if (a.kind != b.kind)
            throw KernelExecutionError("vector size mismatch " +
                                       kind_name(a.kind) + "/" +
                                       kind_name(b.kind));
        r.vec_kind = a.kind;
        r.la = lanes(a);
        r.lb = lanes(b);
    } else if (is_vec(a.kind)) {
        r.vec_kind = a.kind;
        r.la = lanes(a);
        r.lb.assign(vec_len(a.kind), scalar_double(b));
    } else if (is_vec(b.kind)) {
        r.vec_kind = b.kind;
        r.la.assign(vec_len(b.kind), scalar_double(a));
        r.lb = lanes(b);
    } else {
        r.la = lanes(a);
        r.lb = lanes(b);
    }
    return r;
}
double fdiv(double x, double y) {
    if (y == 0.0) {
        if (x == 0.0 || std::isnan(x)) return NAN;
        return std::copysign(INFINITY, x) * std::copysign(1.0, y);
    }
    return x / y;
}
Value arith(const std::string& op, const Value& a, const Value& b) {
    Broadcast bc = broadcast(a, b);
    bool is_float = a.kind == VKind::Float || is_vec(a.kind) ||
                    b.kind == VKind::Float || is_vec(b.kind);
    std::vector<double> out;
    for (size_t n = 0; n < bc.la.size(); ++n) {
        double x = bc.la[n], y = bc.lb[n];
        if (is_float) {
            double r;
            if (op == "+") r = x + y;
            else if (op == "-") r = x - y;
            else if (op == "*") r = x * y;
            else if (op == "/") r = fdiv(x, y);
            else if (op == "%") r = y != 0 ? std::fmod(x, y) : NAN;
            else throw KernelExecutionError("bad float op " + op);
            out.push_back(f32(r));
        } else {
            int64_t xi = (int64_t)x, yi = (int64_t)y;
            __int128 r;
            if (op == "+") r = (__int128)xi + yi;
            else if (op == "-") r = (__int128)xi - yi;
            else if (op == "*") r = (__int128)xi * yi;
            else if (op == "/") {
                if (yi == 0)
                    throw KernelExecutionError("integer division by zero");
                r = xi / yi;  // C truncation, as Python _arith
            } else if (op == "%") {
                if (yi == 0)
                    throw KernelExecutionError("integer modulo by zero");
                r = xi % yi;
            } else if (op == "<<") r = (__int128)xi << (yi & 31);
            else if (op == ">>") r = xi >> (yi & 31);
            else if (op == "&") r = xi & yi;
            else if (op == "|") r = xi | yi;
            else if (op == "^") r = xi ^ yi;
            else throw KernelExecutionError("bad int op " + op);
            bool is_uint = a.kind == VKind::UInt || b.kind == VKind::UInt;
            out.push_back((double)wrap_int128(r, is_uint));
        }
    }
    if (bc.vec_kind) return make_vec(*bc.vec_kind, out);
    if (is_float) return make_float(out[0]);
    bool is_uint = a.kind == VKind::UInt || b.kind == VKind::UInt;
    Value v;
    v.kind = is_uint ? VKind::UInt : VKind::Int;
    v.i = (int64_t)out[0];
    return v;
}
Value compare_op(const std::string& op, const Value& a, const Value& b) {
    Broadcast bc = broadcast(a, b);
    std::vector<int> out;
    for (size_t n = 0; n < bc.la.size(); ++n) {
        double x = bc.la[n], y = bc.lb[n];
        bool r;
        if (op == "<") r = x < y;
        else if (op == "<=") r = x <= y;
        else if (op == ">") r = x > y;
        else if (op == ">=") r = x >= y;
        else if (op == "==") r = x == y;
        else if (op == "!=") r = x != y;
        else throw KernelExecutionError("bad compare " + op);
        out.push_back(r ? 1 : 0);
    }
    if (bc.vec_kind) {
        Value v;
        v.kind = VKind::BoolVec;
        v.vlen = (int)out.size();
        for (size_t i = 0; i < out.size() && i < 4; ++i) v.bv[i] = out[i];
        return v;
    }
    return make_bool(out[0] != 0);
}
Value convert_value(const std::string& kind, const Value& v) {
    // Cast value v to scalar/vector kind (C conversion rules),
    // mirroring gpu_device._convert including its error message.
    if (kind == "float2" || kind == "float3" || kind == "float4") {
        VKind vk = kind == "float2" ? VKind::Float2
                   : kind == "float3" ? VKind::Float3 : VKind::Float4;
        int n = vec_len(vk);
        std::vector<double> data;
        if (is_vec(v.kind)) {
            for (int i = 0; i < v.vlen && (int)data.size() < n; ++i)
                data.push_back(v.v[i]);
            while ((int)data.size() < n) data.push_back(0.0);
        } else {
            data.assign(n, scalar_double(v));
        }
        for (auto& x : data) x = f32(x);
        return make_vec(vk, data);
    }
    double x = scalar_double(v);
    if (kind == "float") return make_float(f32(x));
    if (kind == "int" || kind == "uint" || kind == "long" ||
        kind == "size_t") {
        bool is_uint = kind == "uint" || kind == "size_t";
        uint32_t u;
        if (std::isnan(x)) u = 0;
        else if (std::isinf(x))
            u = x > 0 ? 0x7FFFFFFFu : 0x80000000u;
        else {
            double m = std::fmod(std::trunc(x), 4294967296.0);
            if (m < 0) m += 4294967296.0;
            u = (uint32_t)m;
        }
        Value r;
        r.kind = is_uint ? VKind::UInt : VKind::Int;
        r.i = wrap_u32(u, is_uint);
        return r;
    }
    if (kind == "bool") return make_bool(scalar_truthy(v));
    throw UnsupportedKernel("cast to " + kind);
}

// ------------------------------------------------------------- lexer
struct Token {
    std::string kind;  // num / ident / op / eof
    std::string text;
};
bool is_ident_start(char c) {
    return std::isalpha((unsigned char)c) || c == '_';
}
bool is_ident_char(char c) {
    return std::isalnum((unsigned char)c) || c == '_';
}
std::string strip_and_defines(
    const std::string& source,
    std::map<std::string, std::string>& defines) {
    // /* ... */ then // ... (Python re.sub order), then #define
    // lines: object-like defines are captured, function-like
    // macros are unsupported, other # lines are dropped.
    std::string s = source;
    for (size_t pos = 0;;) {
        size_t begin = s.find("/*", pos);
        if (begin == std::string::npos) break;
        size_t end = s.find("*/", begin + 2);
        if (end == std::string::npos) break;
        s.replace(begin, end + 2 - begin, " ");
        pos = begin + 1;
    }
    for (size_t pos = 0;;) {
        size_t begin = s.find("//", pos);
        if (begin == std::string::npos) break;
        size_t end = s.find('\n', begin);
        if (end == std::string::npos) end = s.size();
        s.replace(begin, end - begin, " ");
        pos = begin + 1;
    }
    std::vector<std::string> lines;
    size_t start = 0;
    while (start <= s.size()) {
        size_t nl = s.find('\n', start);
        if (nl == std::string::npos) {
            lines.push_back(s.substr(start));
            break;
        }
        lines.push_back(s.substr(start, nl - start));
        start = nl + 1;
    }
    std::string body;
    for (const std::string& line : lines) {
        size_t i = 0;
        auto skip_ws = [&] {
            while (i < line.size() &&
                   std::isspace((unsigned char)line[i])) ++i;
        };
        skip_ws();
        if (i < line.size() && line[i] == '#') {
            size_t j = i + 1;
            while (j < line.size() &&
                   std::isspace((unsigned char)line[j])) ++j;
            if (line.compare(j, 6, "define") == 0 &&
                j + 6 < line.size() &&
                std::isspace((unsigned char)line[j + 6])) {
                size_t p = j + 6;
                while (p < line.size() &&
                       std::isspace((unsigned char)line[p])) ++p;
                if (p < line.size() && is_ident_start(line[p])) {
                    size_t name_begin = p;
                    while (p < line.size() && is_ident_char(line[p])) ++p;
                    std::string name =
                        line.substr(name_begin, p - name_begin);
                    // Python regex: \s*(\([^)]*\))?\s*(.*)$ -- a
                    // parenthesised value is read as macro params.
                    size_t q = p;
                    while (q < line.size() &&
                           std::isspace((unsigned char)line[q])) ++q;
                    if (q < line.size() && line[q] == '(') {
                        size_t close = line.find(')', q);
                        if (close != std::string::npos)
                            throw UnsupportedKernel(
                                "function-like macro " + name);
                    }
                    std::string value =
                        q < line.size() ? line.substr(q) : "";
                    size_t last = value.find_last_not_of(" \t\r");
                    defines[name] = last == std::string::npos
                                        ? ""
                                        : value.substr(0, last + 1);
                    continue;
                }
            }
            continue;  // #pragma / #include: no effect here
        }
        body += line;
        body += '\n';
    }
    return body;
}
size_t match_number(const std::string& s, size_t pos) {
    // _TOKEN_RE number alternatives, in order.  Returns length
    // or 0 when no number starts here.
    size_t n = s.size(), i = pos;
    auto digit = [&](size_t p) {
        return p < n && std::isdigit((unsigned char)s[p]);
    };
    if (s[i] == '0' && i + 2 < n && (s[i + 1] == 'x' || s[i + 1] == 'X') &&
        std::isxdigit((unsigned char)s[i + 2])) {
        i += 2;
        while (i < n && std::isxdigit((unsigned char)s[i])) ++i;
        while (i < n && (s[i] == 'u' || s[i] == 'U' || s[i] == 'l' ||
                         s[i] == 'L')) ++i;
        return i - pos;
    }
    auto exponent = [&](size_t p) -> size_t {
        if (p < n && (s[p] == 'e' || s[p] == 'E')) {
            size_t q = p + 1;
            if (q < n && (s[q] == '+' || s[q] == '-')) ++q;
            if (digit(q)) {
                while (digit(q)) ++q;
                return q;
            }
        }
        return p;
    };
    auto float_suffix = [&](size_t p) {
        return p < n && (s[p] == 'f' || s[p] == 'F') ? p + 1 : p;
    };
    if (digit(i)) {
        size_t j = i;
        while (digit(j)) ++j;
        if (j < n && s[j] == '.') {  // \d+\.\d*(exp)?f?
            size_t q = j + 1;
            while (digit(q)) ++q;
            return float_suffix(exponent(q)) - pos;
        }
        size_t q = exponent(j);
        if (q != j) return float_suffix(q) - pos;  // \d+exp f?
        while (j < n && (s[j] == 'u' || s[j] == 'U' || s[j] == 'l' ||
                         s[j] == 'L')) ++j;
        return j - pos;  // \d+[uUlL]*
    }
    if (s[i] == '.' && digit(i + 1)) {  // \.\d+(exp)?f?
        size_t q = i + 1;
        while (digit(q)) ++q;
        return float_suffix(exponent(q)) - pos;
    }
    return 0;
}
std::vector<Token> tokenize(const std::string& source, int depth = 0) {
    if (depth > 64)
        throw UnsupportedKernel("macro expansion too deep");
    std::map<std::string, std::string> defines;
    std::string body = strip_and_defines(source, defines);
    static const char* kMultiOps[] = {
        "<<=", ">>=", "<<", ">>", "<=", ">=", "==", "!=", "&&",
        "||", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
        "++", "--", "->"};
    std::vector<Token> toks;
    size_t pos = 0, n = body.size();
    while (pos < n) {
        char c = body[pos];
        if (std::isspace((unsigned char)c)) { ++pos; continue; }
        if (std::isdigit((unsigned char)c) ||
            (c == '.' && pos + 1 < n &&
             std::isdigit((unsigned char)body[pos + 1]))) {
            size_t len = match_number(body, pos);
            toks.push_back({"num", body.substr(pos, len)});
            pos += len;
            continue;
        }
        if (is_ident_start(c)) {
            size_t begin = pos;
            while (pos < n && is_ident_char(body[pos])) ++pos;
            std::string text = body.substr(begin, pos - begin);
            auto it = defines.find(text);
            if (it != defines.end()) {
                if (!it->second.empty()) {
                    auto sub = tokenize(it->second, depth + 1);
                    sub.pop_back();  // drop eof
                    toks.insert(toks.end(), sub.begin(), sub.end());
                }
                continue;
            }
            toks.push_back({"ident", text});
            continue;
        }
        bool matched = false;
        for (const char* op : kMultiOps) {
            size_t len = std::strlen(op);
            if (body.compare(pos, len, op) == 0) {
                toks.push_back({"op", op});
                pos += len;
                matched = true;
                break;
            }
        }
        if (matched) continue;
        if (std::strchr("+-*/%<>=!&|^~?:;,()[]{} .", c)) {
            toks.push_back({"op", std::string(1, c)});
            ++pos;
            continue;
        }
        throw UnsupportedKernel(std::string("unlexable character '") +
                                c + "' in kernel source");
    }
    toks.push_back({"eof", ""});
    return toks;
}
Value parse_number(const std::string& text) {
    std::string low = text;
    for (auto& c : low) c = (char)std::tolower((unsigned char)c);
    if (low.rfind("0x", 0) == 0) {
        size_t digits = 2;
        while (digits < low.size() &&
               std::isxdigit((unsigned char)low[digits])) ++digits;
        bool is_uint = low.find('u', digits) != std::string::npos;
        uint64_t v = std::stoull(low.substr(2, digits - 2), nullptr, 16);
        Value r;
        r.kind = is_uint ? VKind::UInt : VKind::Int;
        r.i = (int64_t)v;
        return r;
    }
    bool is_float = low.find_first_of(".e") != std::string::npos ||
                    (!low.empty() && low.back() == 'f');
    if (is_float) {
        std::string t = low;
        if (!t.empty() && t.back() == 'f') t.pop_back();
        return make_float(f32(std::stod(t)));
    }
    size_t digits = 0;
    while (digits < low.size() &&
           std::isdigit((unsigned char)low[digits])) ++digits;
    bool is_uint = low.find('u', digits) != std::string::npos;
    Value r;
    r.kind = is_uint ? VKind::UInt : VKind::Int;
    r.i = (int64_t)std::stoull(low.substr(0, digits));
    return r;
}

// ------------------------------------------------------------- parser
enum class NodeKind {
    Block, Decl, ExprStmt, If, For, While, Return, Break, Continue,
    Num, Var, Bin, Un, Pre, Post, Call, Index, Swizzle, Cast, Ctor,
    Ternary, AssignExpr
};
struct Node {
    NodeKind kind;
    std::string text;  // op / type / swizzle components
    std::string name;  // variable / function / buffer name
    Value num;
    std::vector<std::shared_ptr<Node>> kids;
    std::vector<std::shared_ptr<Node>> stmts;  // Block only
    explicit Node(NodeKind k) : kind(k) {}
};
using NodePtr = std::shared_ptr<Node>;
NodePtr make_node(NodeKind k) { return std::make_shared<Node>(k); }

struct ParamDef {
    std::string type;
    std::vector<std::string> quals;
    bool ptr = false;
    std::string name;
};
struct KernelDef {
    std::string name, ret;
    std::vector<ParamDef> params;
    NodePtr body;
    bool kernel = false;
};
const std::set<std::string>& type_names() {
    static const std::set<std::string> s = {
        "float", "float2", "float3", "float4", "int", "uint", "long",
        "size_t", "bool", "uchar", "char", "short", "ushort", "double"};
    return s;
}
const std::set<std::string>& qualifier_names() {
    static const std::set<std::string> s = {
        "__global", "global", "__constant", "constant", "__local",
        "local", "__private", "private", "const", "restrict",
        "__restrict", "volatile", "inline", "__read_only",
        "__write_only", "read_only", "write_only", "__inline",
        "static"};
    return s;
}
struct TypeInfo {
    std::string name;
    std::vector<std::string> quals;
    bool ptr = false;
};
class Parser {
  public:
    explicit Parser(std::vector<Token> toks) : toks_(std::move(toks)) {}
    // Returns {kernels, helpers} by name.
    std::pair<std::map<std::string, std::shared_ptr<KernelDef>>,
              std::map<std::string, std::shared_ptr<KernelDef>>>
    parse_program() {
        std::map<std::string, std::shared_ptr<KernelDef>> kernels, helpers;
        while (peek().kind != "eof") {
            bool is_kernel = false;
            while (peek().text == "__kernel" || peek().text == "kernel" ||
                   peek().text == "__attribute__") {
                if (peek().text == "__attribute__")
                    throw UnsupportedKernel("__attribute__");
                is_kernel = true;
                next();
            }
            TypeInfo ret = parse_type(true);
            Token name_tok = next();
            if (name_tok.kind != "ident")
                throw UnsupportedKernel("expected function name, got '" +
                                        name_tok.text + "'");
            expect("(");
            auto params = parse_params(is_kernel);
            expect(")");
            if (accept(";")) continue;  // prototype
            auto entry = std::make_shared<KernelDef>();
            entry->name = name_tok.text;
            entry->ret = ret.name;
            entry->params = params;
            entry->body = parse_block();
            entry->kernel = is_kernel;
            (is_kernel ? kernels : helpers)[entry->name] = entry;
        }
        if (kernels.empty())
            throw UnsupportedKernel("no __kernel function in source");
        return {kernels, helpers};
    }

  private:
    std::vector<Token> toks_;
    size_t i_ = 0;
    const Token& peek(size_t ahead = 0) const {
        return toks_[std::min(i_ + ahead, toks_.size() - 1)];
    }
    Token next() { return toks_[i_++]; }
    void expect(const std::string& text) {
        Token got = next();
        if (got.text != text)
            throw UnsupportedKernel("expected '" + text + "', got '" +
                                    got.text + "'");
    }
    bool accept(const std::string& text) {
        if (peek().text == text) { ++i_; return true; }
        return false;
    }
    TypeInfo parse_type(bool allow_void = false) {
        TypeInfo t;
        while (qualifier_names().count(peek().text))
            t.quals.push_back(next().text);
        Token tok = next();
        if (tok.text == "void" && allow_void) {
            t.name = "void";
            return t;
        }
        if (!type_names().count(tok.text))
            throw UnsupportedKernel("unsupported type '" + tok.text + "'");
        if (tok.text == "double")
            throw UnsupportedKernel("double (device is float32-only)");
        t.name = tok.text;
        t.ptr = accept("*");
        return t;
    }
    std::vector<ParamDef> parse_params(bool /*is_kernel*/) {
        std::vector<ParamDef> params;
        if (peek().text == ")" ||
            (peek().text == "void" && peek(1).text == ")")) {
            if (peek().text == "void") next();
            return params;
        }
        while (true) {
            TypeInfo t = parse_type();
            Token name = next();
            if (name.kind != "ident")
                throw UnsupportedKernel("parameter without a name");
            if (accept("["))
                throw UnsupportedKernel("array parameter");
            auto has_qual = [&](const char* a, const char* b) {
                return std::find(t.quals.begin(), t.quals.end(), a) !=
                           t.quals.end() ||
                       std::find(t.quals.begin(), t.quals.end(), b) !=
                           t.quals.end();
            };
            if (t.ptr) {
                if (has_qual("__local", "local"))
                    throw UnsupportedKernel("__local parameter");
                if (has_qual("__constant", "constant"))
                    throw UnsupportedKernel("__constant parameter");
                if (t.name != "float4" && t.name != "float" &&
                    t.name != "int" && t.name != "uint")
                    throw UnsupportedKernel("buffer element type " +
                                            t.name);
            } else if (t.name == "float2" || t.name == "float3" ||
                       t.name == "float4") {
                throw UnsupportedKernel("by-value vector parameter " +
                                        t.name);
            }
            params.push_back({t.name, t.quals, t.ptr, name.text});
            if (!accept(",")) break;
        }
        return params;
    }
    NodePtr parse_block() {
        expect("{");
        auto node = make_node(NodeKind::Block);
        while (peek().text != "}") {
            if (peek().kind == "eof")
                throw UnsupportedKernel("unterminated block");
            node->stmts.push_back(parse_stmt());
        }
        expect("}");
        return node;
    }
    bool starts_decl() const {
        size_t i = i_;
        while (qualifier_names().count(toks_[i].text)) ++i;
        return type_names().count(toks_[i].text) != 0;
    }
    NodePtr parse_stmt() {
        std::string text = peek().text;
        if (text == "{") return parse_block();
        if (text == ";") {
            next();
            return make_node(NodeKind::Block);
        }
        if (text == "if") {
            next();
            expect("(");
            auto node = make_node(NodeKind::If);
            node->kids.push_back(parse_expr());
            expect(")");
            node->kids.push_back(parse_stmt());
            if (accept("else")) node->kids.push_back(parse_stmt());
            return node;
        }
        if (text == "for") {
            next();
            expect("(");
            auto node = make_node(NodeKind::For);
            if (peek().text == ";") {
                next();
                node->kids.push_back(make_node(NodeKind::Block));
            } else if (starts_decl()) {
                node->kids.push_back(parse_decl());
            } else {
                auto init = make_node(NodeKind::ExprStmt);
                init->kids.push_back(parse_expr());
                node->kids.push_back(init);
                expect(";");
            }
            node->kids.push_back(peek().text == ";" ? nullptr
                                                    : parse_expr());
            expect(";");
            node->kids.push_back(peek().text == ")" ? nullptr
                                                    : parse_expr());
            expect(")");
            node->kids.push_back(parse_stmt());
            return node;
        }
        if (text == "while") {
            next();
            expect("(");
            auto node = make_node(NodeKind::While);
            node->kids.push_back(parse_expr());
            expect(")");
            node->kids.push_back(parse_stmt());
            return node;
        }
        if (text == "return" || text == "break" || text == "continue") {
            next();
            if (text == "return" && peek().text != ";")
                throw UnsupportedKernel("return with a value in kernel");
            expect(";");
            return make_node(text == "return" ? NodeKind::Return
                             : text == "break" ? NodeKind::Break
                                               : NodeKind::Continue);
        }
        if (text == "do" || text == "switch" || text == "goto")
            throw UnsupportedKernel(text + " statement");
        if (starts_decl()) return parse_decl();
        auto node = make_node(NodeKind::ExprStmt);
        node->kids.push_back(parse_expr());
        expect(";");
        return node;
    }
    NodePtr parse_decl() {
        TypeInfo t = parse_type();
        if (t.ptr)
            throw UnsupportedKernel("local pointer variable");
        std::vector<NodePtr> decls;
        while (true) {
            Token name = next();
            if (name.kind != "ident")
                throw UnsupportedKernel("declaration without a name");
            if (accept("["))
                throw UnsupportedKernel("local array");
            auto node = make_node(NodeKind::Decl);
            node->text = t.name;
            node->name = name.text;
            if (accept("=")) node->kids.push_back(parse_assign_expr());
            decls.push_back(node);
            if (!accept(",")) break;
        }
        expect(";");
        if (decls.size() == 1) return decls[0];
        auto block = make_node(NodeKind::Block);
        block->stmts = decls;
        return block;
    }
    NodePtr parse_expr() { return parse_assign_expr(); }
    NodePtr parse_assign_expr() {
        NodePtr lhs = parse_ternary();
        static const std::set<std::string> kAssignOps = {
            "=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
            "<<=", ">>="};
        if (kAssignOps.count(peek().text)) {
            std::string op = next().text;
            if (lhs->kind != NodeKind::Var &&
                lhs->kind != NodeKind::Index &&
                lhs->kind != NodeKind::Swizzle)
                throw UnsupportedKernel("assignment to non-lvalue");
            auto node = make_node(NodeKind::AssignExpr);
            node->text = op;
            node->kids = {lhs, parse_assign_expr()};
            return node;
        }
        return lhs;
    }
    NodePtr parse_ternary() {
        NodePtr cond = parse_binary(0);
        if (accept("?")) {
            auto node = make_node(NodeKind::Ternary);
            node->kids.push_back(cond);
            node->kids.push_back(parse_assign_expr());
            expect(":");
            node->kids.push_back(parse_ternary());
            return node;
        }
        return cond;
    }
    NodePtr parse_binary(int level) {
        static const std::vector<std::vector<std::string>> kLevels = {
            {"||"}, {"&&"}, {"|"}, {"^"}, {"&"}, {"==", "!="},
            {"<", "<=", ">", ">="}, {"<<", ">>"}, {"+", "-"},
            {"*", "/", "%"}};
        if (level >= (int)kLevels.size()) return parse_unary();
        NodePtr left = parse_binary(level + 1);
        while (std::find(kLevels[level].begin(), kLevels[level].end(),
                         peek().text) != kLevels[level].end()) {
            std::string op = next().text;
            NodePtr right = parse_binary(level + 1);
            auto node = make_node(NodeKind::Bin);
            node->text = op;
            node->kids = {left, right};
            left = node;
        }
        return left;
    }
    std::vector<NodePtr> parse_args() {
        std::vector<NodePtr> args;
        if (peek().text != ")") {
            while (true) {
                args.push_back(parse_assign_expr());
                if (!accept(",")) break;
            }
        }
        expect(")");
        return args;
    }
    NodePtr parse_unary() {
        std::string text = peek().text;
        if (text == "-" || text == "+" || text == "!" || text == "~") {
            next();
            auto node = make_node(NodeKind::Un);
            node->text = text;
            node->kids = {parse_unary()};
            return node;
        }
        if (text == "++" || text == "--") {
            next();
            NodePtr operand = parse_unary();
            if (operand->kind != NodeKind::Var)
                throw UnsupportedKernel("prefix " + text +
                                        " on non-variable");
            auto node = make_node(NodeKind::Pre);
            node->text = text;
            node->name = operand->name;
            return node;
        }
        if (text == "(") {
            // cast or constructor: (type)expr / (float4)(a,b,c,d)
            size_t save = i_;
            next();
            if (type_names().count(peek().text) && peek(1).text == ")") {
                std::string type_name = next().text;
                expect(")");
                bool vec = type_name == "float2" ||
                           type_name == "float3" ||
                           type_name == "float4";
                if (peek().text == "(" && vec) {
                    next();
                    auto node = make_node(NodeKind::Ctor);
                    node->text = type_name;
                    node->kids = parse_args();
                    return node;
                }
                auto node = make_node(NodeKind::Cast);
                node->text = type_name;
                node->kids = {parse_unary()};
                return node;
            }
            i_ = save;
        }
        return parse_postfix();
    }
    NodePtr parse_postfix() {
        NodePtr expr = parse_primary();
        while (true) {
            std::string text = peek().text;
            if (text == "[") {
                if (expr->kind != NodeKind::Var)
                    throw UnsupportedKernel("indexing a non-buffer");
                next();
                auto node = make_node(NodeKind::Index);
                node->name = expr->name;
                node->kids = {parse_expr()};
                expect("]");
                expr = node;
            } else if (text == ".") {
                next();
                Token comp = next();
                if (comp.kind != "ident" && comp.kind != "num")
                    throw UnsupportedKernel("bad swizzle");
                auto node = make_node(NodeKind::Swizzle);
                node->text = comp.text;
                node->kids = {expr};
                expr = node;
            } else if (text == "++" || text == "--") {
                next();
                if (expr->kind != NodeKind::Var)
                    throw UnsupportedKernel("postfix " + text +
                                            " on non-var");
                auto node = make_node(NodeKind::Post);
                node->text = text;
                node->name = expr->name;
                expr = node;
            } else {
                return expr;
            }
        }
    }
    NodePtr parse_primary() {
        Token tok = next();
        if (tok.kind == "num") {
            auto node = make_node(NodeKind::Num);
            node->num = parse_number(tok.text);
            return node;
        }
        if (tok.text == "(") {
            NodePtr expr = parse_expr();
            expect(")");
            return expr;
        }
        if (tok.kind == "ident") {
            if (peek().text == "(") {
                next();
                std::vector<NodePtr> args = parse_args();
                bool vec_ctor = type_names().count(tok.text) &&
                                (tok.text == "float2" ||
                                 tok.text == "float3" ||
                                 tok.text == "float4");
                auto node = make_node(vec_ctor ? NodeKind::Ctor
                                               : NodeKind::Call);
                node->text = tok.text;
                node->name = tok.text;
                node->kids = args;
                return node;
            }
            auto node = make_node(NodeKind::Var);
            node->name = tok.text;
            return node;
        }
        throw UnsupportedKernel("unexpected token '" + tok.text + "'");
    }
};

// ------------------------------------------------------------- executor
struct Mem {
    std::vector<uint8_t> data;
    uint64_t flags = 0;
    bool host_backed = false;
};
struct Program {
    std::string source;
    std::map<std::string, std::shared_ptr<KernelDef>> kernels;
    std::string build_log;
    bool built = false;
};
struct KernelArg {
    std::string kind;  // "mem" / "float" / int param type
    uint64_t mem_token = 0;
    double f = 0;
    int64_t i = 0;
};
struct Kernel {
    std::shared_ptr<Program> program;
    std::string name;
    std::shared_ptr<KernelDef> defn;
    std::map<int, KernelArg> args;
};

struct ReturnSignal {};
struct BreakSignal {};
struct ContinueSignal {};

std::vector<int> swizzle_indices(const std::string& comps) {
    static const std::map<std::string, int> kSwizzle = [] {
        std::map<std::string, int> m;
        const char* xyzw = "xyzw";
        const char* rgba = "rgba";
        for (int i = 0; i < 4; ++i) {
            m[std::string(1, xyzw[i])] = i;
            m[std::string(1, rgba[i])] = i;
            m["s" + std::to_string(i)] = i;
            m["S" + std::to_string(i)] = i;
        }
        return m;
    }();
    auto it = kSwizzle.find(comps);
    if (it != kSwizzle.end() && comps.size() > 1) return {it->second};
    std::vector<int> indices;
    for (char ch : comps) {
        auto cit = kSwizzle.find(std::string(1, ch));
        if (cit == kSwizzle.end())
            throw UnsupportedKernel(std::string("swizzle component '") +
                                    ch + "'");
        indices.push_back(cit->second);
    }
    if (indices.empty() || indices.size() > 4)
        throw UnsupportedKernel("swizzle '" + comps + "'");
    return indices;
}
double py_min(double a, double b) { return b < a ? b : a; }
double py_max(double a, double b) { return b > a ? b : a; }
using BuiltinFn = std::function<Value(const std::vector<Value>&)>;
BuiltinFn builtin_unary(std::function<double(double)> fn) {
    return [fn](const std::vector<Value>& args) {
        const Value& v = args[0];
        if (is_vec(v.kind)) {
            std::vector<double> out;
            for (int i = 0; i < v.vlen; ++i) out.push_back(f32(fn(v.v[i])));
            return make_vec(v.kind, out);
        }
        return make_float(f32(fn(scalar_double(v))));
    };
}
BuiltinFn builtin_binary(std::function<double(double, double)> fn) {
    return [fn](const std::vector<Value>& args) {
        Broadcast bc = broadcast(args[0], args[1]);
        std::vector<double> out;
        for (size_t i = 0; i < bc.la.size(); ++i)
            out.push_back(f32(fn(bc.la[i], bc.lb[i])));
        return bc.vec_kind ? make_vec(*bc.vec_kind, out)
                           : make_float(out[0]);
    };
}
const std::map<std::string, BuiltinFn>& builtins() {
    static const std::map<std::string, BuiltinFn> table = [] {
        std::map<std::string, BuiltinFn> t;
        auto safe = [](std::function<double(double)> fn) {
            return [fn](double x) {
                double r = fn(x);
                return std::isnan(r) && !std::isnan(x) ? NAN : r;
            };
        };
        t["fabs"] = builtin_unary([](double x) { return std::fabs(x); });
        t["sqrt"] = builtin_unary(safe([](double x) { return std::sqrt(x); }));
        t["floor"] = builtin_unary([](double x) { return std::floor(x); });
        t["ceil"] = builtin_unary([](double x) { return std::ceil(x); });
        t["trunc"] = builtin_unary([](double x) { return std::trunc(x); });
        t["round"] = builtin_unary([](double x) {
            return x >= 0 ? std::floor(x + 0.5) : std::ceil(x - 0.5);
        });
        t["exp"] = builtin_unary(safe([](double x) { return std::exp(x); }));
        t["log"] = builtin_unary(safe([](double x) { return std::log(x); }));
        t["sin"] = builtin_unary([](double x) { return std::sin(x); });
        t["cos"] = builtin_unary([](double x) { return std::cos(x); });
        t["tan"] = builtin_unary([](double x) { return std::tan(x); });
        t["asin"] = builtin_unary(safe([](double x) { return std::asin(x); }));
        t["acos"] = builtin_unary(safe([](double x) { return std::acos(x); }));
        t["atan"] = builtin_unary([](double x) { return std::atan(x); });
        t["fmin"] = builtin_binary(py_min);
        t["fmax"] = builtin_binary(py_max);
        t["pow"] = builtin_binary([](double x, double y) {
            double r = std::pow(x, y);
            return r;
        });
        t["atan2"] = builtin_binary(
            [](double y, double x) { return std::atan2(y, x); });
        t["fmod"] = builtin_binary([](double x, double y) {
            return y ? std::fmod(x, y) : NAN;
        });
        t["clamp"] = [](const std::vector<Value>& args) {
            Broadcast bc = broadcast(args[0], args[1]);
            Broadcast bc2 = broadcast(args[0], args[2]);
            std::vector<double> la = bc.la, lb = bc.lb, lc = bc2.lb;
            std::optional<VKind> vec_kind = bc.vec_kind;
            if (!vec_kind && is_vec(args[2].kind)) {
                vec_kind = args[2].kind;
                la.assign(vec_len(*vec_kind), la[0]);
                lb.assign(vec_len(*vec_kind), lb[0]);
            }
            // Python zip() truncation semantics, mirrored.
            size_t n = std::min({la.size(), lb.size(), lc.size()});
            std::vector<double> out;
            for (size_t i = 0; i < n; ++i)
                out.push_back(f32(py_min(py_max(la[i], lb[i]), lc[i])));
            return vec_kind ? make_vec(*vec_kind, out)
                            : make_float(out[0]);
        };
        auto minmax = [](bool is_min) {
            return [is_min](const std::vector<Value>& args) {
                const Value& a = args[0];
                const Value& b = args[1];
                if (is_vec(a.kind) || is_vec(b.kind) ||
                    a.kind == VKind::Float || b.kind == VKind::Float)
                    return builtin_binary(is_min ? py_min : py_max)(args);
                Value r;
                r.kind = a.kind;
                int64_t x = (int64_t)scalar_double(a);
                int64_t y = (int64_t)scalar_double(b);
                r.i = is_min ? std::min(x, y) : std::max(x, y);
                if (r.kind == VKind::Bool) r.b = r.i != 0;
                return r;
            };
        };
        t["min"] = minmax(true);
        t["max"] = minmax(false);
        t["mix"] = [](const std::vector<Value>& args) {
            Broadcast bc = broadcast(args[0], args[1]);
            Broadcast bc2 = broadcast(args[0], args[2]);
            size_t n = std::min(
                {bc.la.size(), bc.lb.size(), bc2.lb.size()});
            std::vector<double> out;
            for (size_t i = 0; i < n; ++i)
                out.push_back(
                    f32(bc.la[i] + (bc.lb[i] - bc.la[i]) * bc2.lb[i]));
            return bc.vec_kind ? make_vec(*bc.vec_kind, out)
                               : make_float(out[0]);
        };
        t["dot"] = [](const std::vector<Value>& args) {
            const Value& a = args[0];
            const Value& b = args[1];
            if (!is_vec(a.kind) || !is_vec(b.kind))
                throw KernelExecutionError("dot() needs vectors");
            double sum = 0;
            for (int i = 0; i < std::min(a.vlen, b.vlen); ++i)
                sum += (double)a.v[i] * (double)b.v[i];
            return make_float(f32(sum));
        };
        t["length"] = [](const std::vector<Value>& args) {
            const Value& a = args[0];
            if (is_vec(a.kind)) {
                double sum = 0;
                for (int i = 0; i < a.vlen; ++i)
                    sum += (double)a.v[i] * (double)a.v[i];
                return make_float(f32(std::sqrt(sum)));
            }
            return make_float(f32(std::fabs(scalar_double(a))));
        };
        t["normalize"] = [](const std::vector<Value>& args) {
            const Value& a = args[0];
            if (!is_vec(a.kind))
                throw KernelExecutionError("normalize() needs a vector");
            double sum = 0;
            for (int i = 0; i < a.vlen; ++i)
                sum += (double)a.v[i] * (double)a.v[i];
            double n = std::sqrt(sum);
            std::vector<double> out;
            for (int i = 0; i < a.vlen; ++i)
                out.push_back(n == 0 ? 0.0 : f32(a.v[i] / n));
            return make_vec(a.kind, out);
        };
        t["convert_float"] = [](const std::vector<Value>& args) {
            return convert_value("float", args[0]);
        };
        t["convert_int"] = [](const std::vector<Value>& args) {
            return convert_value("int", args[0]);
        };
        t["convert_uint"] = [](const std::vector<Value>& args) {
            return convert_value("uint", args[0]);
        };
        return t;
    }();
    return table;
}
void validate_calls(
    const NodePtr& node,
    const std::map<std::string, std::shared_ptr<KernelDef>>& helpers) {
    if (!node) return;
    if (node->kind == NodeKind::Call) {
        const std::string& name = node->name;
        if (helpers.count(name))
            throw UnsupportedKernel(
                "call to helper function " + name +
                "() (not inlined by this executor)");
        if (!builtins().count(name) && name.rfind("get_", 0) != 0)
            throw UnsupportedKernel("call to " + name + "()");
    }
    for (const auto& kid : node->kids) validate_calls(kid, helpers);
    for (const auto& stmt : node->stmts) validate_calls(stmt, helpers);
}
// Parse + validate.  Helper (non-kernel) functions are parsed
// but calls to them are rejected at build validation.
std::pair<std::map<std::string, std::shared_ptr<KernelDef>>,
          std::map<std::string, std::shared_ptr<KernelDef>>>
compile_kernel_source(const std::string& source) {
    auto parsed = Parser(tokenize(source)).parse_program();
    for (const auto& kv : parsed.first)
        validate_calls(kv.second->body, parsed.second);
    return parsed;
}

class WorkItem {
  public:
    WorkItem(std::shared_ptr<KernelDef> kernel,
             const std::vector<KernelArg>& args,
             const std::map<uint64_t, Mem*>& mem_by_token,
             std::vector<uint64_t> gid, std::vector<uint64_t> gsize,
             std::optional<std::vector<uint64_t>> lsize)
        : kernel_(std::move(kernel)), gid_(std::move(gid)),
          gsize_(std::move(gsize)), lsize_(std::move(lsize)) {
        for (size_t i = 0; i < kernel_->params.size(); ++i) {
            const ParamDef& param = kernel_->params[i];
            const KernelArg& value = args[i];
            if (param.ptr) {
                auto it = mem_by_token.find(value.mem_token);
                buffers_[param.name] = {
                    it == mem_by_token.end() ? nullptr : it->second,
                    param.type};
            } else {
                Value raw;
                if (value.kind == "float")
                    raw = make_float(value.f);
                else if (value.kind == "uint" || value.kind == "size_t")
                    raw = make_uint(value.i);
                else
                    raw = make_int(value.i);
                env_[param.name] = convert_value(param.type, raw);
            }
        }
    }
    void run() {
        try {
            stmt(kernel_->body);
        } catch (const ReturnSignal&) {
        }
    }

  private:
    std::shared_ptr<KernelDef> kernel_;
    std::map<std::string, Value> env_;
    std::map<std::string, std::pair<Mem*, std::string>> buffers_;
    std::vector<uint64_t> gid_, gsize_;
    std::optional<std::vector<uint64_t>> lsize_;
    int64_t loop_count_ = 0;

    Value elem(const std::string& name, const Value& index) {
        auto [mem, elem_type] = buffers_[name];
        int64_t idx = (int64_t)scalar_double(index);
        if (elem_type == "float4") {
            int64_t off = idx * 16;
            if (!mem || idx < 0 || off + 16 > (int64_t)mem->data.size())
                throw KernelExecutionError(
                    "buffer " + name + "[" + std::to_string(idx) +
                    "] out of bounds (" +
                    std::to_string(mem ? mem->data.size() : 0) +
                    " bytes)");
            std::vector<double> lanes;
            for (int i = 0; i < 4; ++i) {
                float f;
                std::memcpy(&f, mem->data.data() + off + 4 * i, 4);
                lanes.push_back(f);
            }
            return make_vec(VKind::Float4, lanes);
        }
        int64_t off = idx * 4;
        if (!mem || idx < 0 || off + 4 > (int64_t)mem->data.size())
            throw KernelExecutionError("buffer " + name + "[" +
                                       std::to_string(idx) +
                                       "] out of bounds");
        uint32_t bits;
        std::memcpy(&bits, mem->data.data() + off, 4);
        if (elem_type == "float") {
            float f;
            std::memcpy(&f, &bits, 4);
            return make_float(f);
        }
        if (elem_type == "uint") return make_uint((int64_t)bits);
        return make_int((int32_t)bits);
    }
    Value store_elem(const std::string& name, const Value& index,
                     const Value& value) {
        auto [mem, elem_type] = buffers_[name];
        int64_t idx = (int64_t)scalar_double(index);
        if (elem_type == "float4") {
            int64_t off = idx * 16;
            if (!mem || idx < 0 || off + 16 > (int64_t)mem->data.size())
                throw KernelExecutionError("buffer " + name + "[" +
                                           std::to_string(idx) +
                                           "] out of bounds");
            Value v = convert_value("float4", value);
            for (int i = 0; i < 4; ++i) {
                float f = v.v[i];
                std::memcpy(mem->data.data() + off + 4 * i, &f, 4);
            }
            return v;
        }
        Value v = convert_value(elem_type, value);
        int64_t off = idx * 4;
        if (!mem || idx < 0 || off + 4 > (int64_t)mem->data.size())
            throw KernelExecutionError("buffer " + name + "[" +
                                       std::to_string(idx) +
                                       "] out of bounds");
        uint32_t bits;
        if (elem_type == "float") {
            float f = (float)v.f;
            std::memcpy(&bits, &f, 4);
        } else {
            bits = (uint32_t)v.i;
        }
        std::memcpy(mem->data.data() + off, &bits, 4);
        return v;
    }
    void tick() {
        if (++loop_count_ > kMaxLoopIterations)
            throw KernelExecutionError(
                "loop iteration cap " +
                std::to_string(kMaxLoopIterations) + " exceeded");
    }
    void stmt(const NodePtr& node) {
        switch (node->kind) {
            case NodeKind::Block:
                for (const auto& s : node->stmts) stmt(s);
                break;
            case NodeKind::Decl: {
                if (!node->kids.empty()) {
                    env_[node->name] =
                        convert_value(node->text, expr(node->kids[0]));
                } else if (node->text == "float2" ||
                           node->text == "float3" ||
                           node->text == "float4") {
                    VKind vk = node->text == "float2" ? VKind::Float2
                               : node->text == "float3"
                                   ? VKind::Float3
                                   : VKind::Float4;
                    env_[node->name] = make_vec(
                        vk, std::vector<double>(vec_len(vk), 0.0));
                } else {
                    env_[node->name] =
                        convert_value(node->text, make_int(0));
                }
                break;
            }
            case NodeKind::ExprStmt:
                expr(node->kids[0]);
                break;
            case NodeKind::If:
                if (scalar_truthy(expr(node->kids[0])))
                    stmt(node->kids[1]);
                else if (node->kids.size() > 2)
                    stmt(node->kids[2]);
                break;
            case NodeKind::For: {
                stmt(node->kids[0]);
                while (!node->kids[1] ||
                       scalar_truthy(expr(node->kids[1]))) {
                    tick();
                    try {
                        stmt(node->kids[3]);
                    } catch (const BreakSignal&) {
                        break;
                    } catch (const ContinueSignal&) {
                    }
                    if (node->kids[2]) expr(node->kids[2]);
                }
                break;
            }
            case NodeKind::While:
                while (scalar_truthy(expr(node->kids[0]))) {
                    tick();
                    try {
                        stmt(node->kids[1]);
                    } catch (const BreakSignal&) {
                        break;
                    } catch (const ContinueSignal&) {
                    }
                }
                break;
            case NodeKind::Return: throw ReturnSignal();
            case NodeKind::Break: throw BreakSignal();
            case NodeKind::Continue: throw ContinueSignal();
            default:
                throw UnsupportedKernel("statement");
        }
    }
    Value assign(const NodePtr& lhs, const std::string& op,
                 Value rhs) {
        if (op != "=")
            rhs = arith(op.substr(0, op.size() - 1), expr(lhs), rhs);
        switch (lhs->kind) {
            case NodeKind::Var: {
                auto it = env_.find(lhs->name);
                if (it == env_.end())
                    throw KernelExecutionError("assign to undeclared " +
                                               lhs->name);
                it->second = it->second.kind == VKind::BoolVec
                                 ? rhs
                                 : convert_value(
                                       kind_name(it->second.kind), rhs);
                return it->second;
            }
            case NodeKind::Index:
                return store_elem(lhs->name, expr(lhs->kids[0]), rhs);
            case NodeKind::Swizzle: {
                std::vector<int> indices = swizzle_indices(lhs->text);
                Value cur = expr(lhs->kids[0]);
                if (!is_vec(cur.kind))
                    throw KernelExecutionError(
                        "swizzle assign on scalar");
                std::vector<double> data;
                for (int i = 0; i < cur.vlen; ++i) data.push_back(cur.v[i]);
                if (indices.size() == 1) {
                    if (indices[0] >= (int)data.size())
                        throw KernelExecutionError(
                            "swizzle index out of range");
                    data[indices[0]] = scalar_double(rhs);
                } else {
                    if (!is_vec(rhs.kind) ||
                        rhs.vlen != (int)indices.size())
                        throw KernelExecutionError(
                            "swizzle assign mismatch");
                    for (size_t i = 0; i < indices.size(); ++i) {
                        if (indices[i] >= (int)data.size())
                            throw KernelExecutionError(
                                "swizzle index out of range");
                        data[indices[i]] = rhs.v[i];
                    }
                }
                for (auto& x : data) x = f32(x);
                return assign(lhs->kids[0], "=",
                              make_vec(cur.kind, data));
            }
            default:
                throw UnsupportedKernel("lvalue");
        }
    }
    Value expr(const NodePtr& node) {
        switch (node->kind) {
            case NodeKind::Num:
                return node->num;
            case NodeKind::Var: {
                auto it = env_.find(node->name);
                if (it != env_.end()) return it->second;
                if (node->name == "M_PI" || node->name == "M_PI_F")
                    return make_float(f32(3.14159265358979323846));
                if (node->name == "M_E")
                    return make_float(f32(2.71828182845904523536));
                if (node->name == "true") return make_bool(true);
                if (node->name == "false") return make_bool(false);
                if (buffers_.count(node->name))
                    throw UnsupportedKernel(
                        "buffer " + node->name +
                        " used as a value (pointer arithmetic)");
                throw KernelExecutionError("undeclared identifier " +
                                           node->name);
            }
            case NodeKind::Index: {
                if (!buffers_.count(node->name))
                    throw KernelExecutionError("indexing non-buffer " +
                                               node->name);
                return elem(node->name, expr(node->kids[0]));
            }
            case NodeKind::Swizzle: {
                Value base = expr(node->kids[0]);
                std::vector<int> indices = swizzle_indices(node->text);
                if (!is_vec(base.kind))
                    throw KernelExecutionError("swizzle of scalar");
                std::vector<double> vals;
                for (int i : indices) {
                    if (i >= base.vlen)
                        throw KernelExecutionError(
                            "swizzle index out of range");
                    vals.push_back(base.v[i]);
                }
                if (vals.size() == 1) return make_float(vals[0]);
                VKind vk = vals.size() == 2 ? VKind::Float2
                           : vals.size() == 3 ? VKind::Float3
                                              : VKind::Float4;
                return make_vec(vk, vals);
            }
            case NodeKind::Cast:
                return convert_value(node->text, expr(node->kids[0]));
            case NodeKind::Ctor: {
                std::vector<double> flat;
                for (const auto& arg : node->kids) {
                    Value v = expr(arg);
                    if (is_vec(v.kind))
                        for (int i = 0; i < v.vlen; ++i)
                            flat.push_back(v.v[i]);
                    else
                        flat.push_back(scalar_double(v));
                }
                VKind vk = node->text == "float2" ? VKind::Float2
                           : node->text == "float3" ? VKind::Float3
                                                    : VKind::Float4;
                int n = vec_len(vk);
                if (flat.size() == 1) flat.assign(n, flat[0]);
                if ((int)flat.size() != n)
                    throw KernelExecutionError(
                        node->text + " constructor with " +
                        std::to_string(flat.size()) + " components");
                for (auto& x : flat) x = f32(x);
                return make_vec(vk, flat);
            }
            case NodeKind::Un: {
                Value v = expr(node->kids[0]);
                const std::string& op = node->text;
                if (op == "!") return make_bool(!scalar_truthy(v));
                if (op == "+") return v;
                if (is_vec(v.kind)) {
                    if (op == "-") {
                        std::vector<double> out;
                        for (int i = 0; i < v.vlen; ++i)
                            out.push_back(f32(-(double)v.v[i]));
                        return make_vec(v.kind, out);
                    }
                    throw UnsupportedKernel("unary " + op + " on vector");
                }
                if (op == "-") {
                    if (v.kind == VKind::Float)
                        return make_float(f32(-v.f));
                    bool is_uint = v.kind == VKind::UInt;
                    Value r;
                    r.kind = v.kind;
                    r.i = wrap_int128(-(__int128)v.i, is_uint);
                    if (r.kind == VKind::Bool) r.b = r.i != 0;
                    return r;
                }
                if (op == "~") {
                    Value r;
                    r.kind = v.kind;
                    int64_t wrapped = wrap_int128(
                        ~(__int128)(int64_t)scalar_double(v),
                        v.kind == VKind::UInt);
                    if (r.kind == VKind::Float) r.f = (double)wrapped;
                    else r.i = wrapped;
                    if (r.kind == VKind::Bool) r.b = wrapped != 0;
                    return r;
                }
                throw UnsupportedKernel("unary " + op);
            }
            case NodeKind::Pre:
            case NodeKind::Post: {
                auto it = env_.find(node->name);
                if (it == env_.end())
                    throw KernelExecutionError(node->text +
                                               " on undeclared");
                Value old = it->second;
                Value updated = arith(node->text == "++" ? "+" : "-",
                                      old, make_int(1));
                it->second =
                    convert_value(kind_name(old.kind), updated);
                return node->kind == NodeKind::Pre ? it->second : old;
            }
            case NodeKind::AssignExpr:
                return assign(node->kids[0], node->text,
                              expr(node->kids[1]));
            case NodeKind::Ternary:
                return expr(node->kids[scalar_truthy(
                                           expr(node->kids[0]))
                                           ? 1
                                           : 2]);
            case NodeKind::Bin: {
                const std::string& op = node->text;
                if (op == "&&") {
                    if (!scalar_truthy(expr(node->kids[0])))
                        return make_bool(false);
                    return make_bool(
                        scalar_truthy(expr(node->kids[1])));
                }
                if (op == "||") {
                    if (scalar_truthy(expr(node->kids[0])))
                        return make_bool(true);
                    return make_bool(
                        scalar_truthy(expr(node->kids[1])));
                }
                Value left = expr(node->kids[0]);
                Value right = expr(node->kids[1]);
                if (op == "<" || op == "<=" || op == ">" ||
                    op == ">=" || op == "==" || op == "!=")
                    return compare_op(op, left, right);
                return arith(op, left, right);
            }
            case NodeKind::Call:
                return call(node->name, node->kids);
            default:
                throw UnsupportedKernel("expression");
        }
    }
    Value call(const std::string& name,
               const std::vector<NodePtr>& arg_nodes) {
        static const std::set<std::string> kGetFns = {
            "get_global_id", "get_global_size", "get_local_id",
            "get_local_size", "get_group_id", "get_num_groups",
            "get_work_dim"};
        if (kGetFns.count(name)) {
            if (name == "get_work_dim")
                return make_uint((int64_t)gsize_.size());
            if (arg_nodes.empty())
                throw KernelExecutionError(name + " needs a dimension");
            int64_t dim = (int64_t)scalar_double(expr(arg_nodes[0]));
            if (dim < 0 || dim >= 3)
                throw KernelExecutionError("bad dimension " +
                                           std::to_string(dim));
            uint64_t gid = dim < (int64_t)gid_.size() ? gid_[dim] : 0;
            uint64_t gsize =
                dim < (int64_t)gsize_.size() ? gsize_[dim] : 1;
            uint64_t lsize = lsize_ && dim < (int64_t)lsize_->size()
                                 ? (*lsize_)[dim]
                                 : gsize;
            uint64_t value;
            if (name == "get_global_id") value = gid;
            else if (name == "get_global_size") value = gsize;
            else if (name == "get_local_id")
                value = lsize ? gid % lsize : 0;
            else if (name == "get_local_size") value = lsize;
            else if (name == "get_group_id")
                value = lsize ? gid / lsize : 0;
            else  // get_num_groups
                value = lsize ? (gsize + lsize - 1) / lsize : 1;
            return make_uint((int64_t)value);
        }
        std::vector<Value> args;
        for (const auto& arg : arg_nodes) args.push_back(expr(arg));
        auto it = builtins().find(name);
        if (it == builtins().end())
            throw UnsupportedKernel("call to " + name + "()");
        return it->second(args);
    }
};

}  // namespace gpu_impl

struct EmulatedOpenCLDevice::Impl {
    struct Object {
        std::shared_ptr<gpu_impl::Mem> mem;
        std::shared_ptr<gpu_impl::Program> program;
        std::shared_ptr<gpu_impl::Kernel> kernel;
    };
    std::map<uint64_t, Object> objects;
};

EmulatedOpenCLDevice::EmulatedOpenCLDevice()
    : impl_(std::make_shared<Impl>()),
      next_token_(gpu_impl::kTokenBase) {
    platform = token();
    device = token();
    context = token();
    queue = token();
}
EmulatedOpenCLDevice::~EmulatedOpenCLDevice() = default;
uint64_t EmulatedOpenCLDevice::token() {
    uint64_t tok = next_token_;
    next_token_ += 0x10;
    return tok;
}
std::pair<uint64_t, int> EmulatedOpenCLDevice::create_buffer(
    uint64_t size, uint64_t flags,
    const std::vector<uint8_t>* host_bytes) {
    if (size == 0) return {0, cl::kInvalidValue};
    auto mem = std::make_shared<gpu_impl::Mem>();
    mem->data.assign((size_t)size, 0);
    mem->flags = flags;
    if (host_bytes) {
        size_t n = std::min<size_t>(host_bytes->size(), (size_t)size);
        std::memcpy(mem->data.data(), host_bytes->data(), n);
    }
    uint64_t tok = token();
    impl_->objects[tok].mem = mem;
    return {tok, cl::kSuccess};
}
std::vector<uint8_t>* EmulatedOpenCLDevice::buffer_data(uint64_t tok) {
    auto it = impl_->objects.find(tok);
    if (it == impl_->objects.end() || !it->second.mem) return nullptr;
    return &it->second.mem->data;
}
const std::vector<uint8_t>* EmulatedOpenCLDevice::buffer_data(
    uint64_t tok) const {
    auto it = impl_->objects.find(tok);
    if (it == impl_->objects.end() || !it->second.mem) return nullptr;
    return &it->second.mem->data;
}
int EmulatedOpenCLDevice::release(uint64_t tok) {
    return impl_->objects.erase(tok) ? cl::kSuccess : cl::kInvalidValue;
}
std::pair<uint64_t, int> EmulatedOpenCLDevice::create_program(
    const std::string& source) {
    auto prog = std::make_shared<gpu_impl::Program>();
    prog->source = source;
    uint64_t tok = token();
    impl_->objects[tok].program = prog;
    return {tok, cl::kSuccess};
}
int EmulatedOpenCLDevice::build_program(uint64_t tok) {
    auto it = impl_->objects.find(tok);
    if (it == impl_->objects.end() || !it->second.program)
        return cl::kInvalidProgram;
    auto prog = it->second.program;
    try {
        prog->kernels =
            gpu_impl::compile_kernel_source(prog->source).first;
    } catch (const UnsupportedKernel& exc) {
        prog->built = false;
        prog->build_log =
            "emulated OpenCL device: kernel outside executed "
            "subset: " +
            std::string(exc.what());
        build_failures.push_back(prog->build_log);
        return cl::kBuildProgramFailure;
    }
    prog->built = true;
    prog->build_log = "emulated OpenCL device: build ok (subset)";
    return cl::kSuccess;
}
std::string EmulatedOpenCLDevice::build_log(uint64_t tok) const {
    auto it = impl_->objects.find(tok);
    if (it == impl_->objects.end() || !it->second.program) return "";
    return it->second.program->build_log;
}
std::pair<uint64_t, int> EmulatedOpenCLDevice::create_kernel(
    uint64_t program_token, const std::string& name) {
    auto it = impl_->objects.find(program_token);
    if (it == impl_->objects.end() || !it->second.program)
        return {0, cl::kInvalidProgram};
    auto prog = it->second.program;
    if (!prog->built) return {0, cl::kInvalidProgramExecutable};
    auto kit = prog->kernels.find(name);
    if (kit == prog->kernels.end()) return {0, cl::kInvalidKernelName};
    auto kernel = std::make_shared<gpu_impl::Kernel>();
    kernel->program = prog;
    kernel->name = name;
    kernel->defn = kit->second;
    uint64_t tok = token();
    impl_->objects[tok].kernel = kernel;
    GpuRegisteredKernel record;
    record.name = name;
    record.source_sha256 = gpu_impl::sha256_hex(prog->source);
    record.source_bytes = prog->source.size();
    for (const auto& p : kit->second->params)
        record.params.push_back({p.type, p.ptr, p.name});
    registered_kernels.push_back(record);
    return {tok, cl::kSuccess};
}
int EmulatedOpenCLDevice::set_kernel_arg(uint64_t kernel_token,
                                         uint32_t index, uint64_t size,
                                         const uint8_t* raw,
                                         size_t raw_size) {
    auto it = impl_->objects.find(kernel_token);
    if (it == impl_->objects.end() || !it->second.kernel)
        return cl::kInvalidKernel;
    auto kernel = it->second.kernel;
    const auto& params = kernel->defn->params;
    if (index >= params.size()) return cl::kInvalidArgIndex;
    const auto& param = params[index];
    gpu_impl::KernelArg arg;
    if (param.ptr) {
        if (size != 8 || raw_size < 8) return cl::kInvalidArgSize;
        uint64_t mem_token;
        std::memcpy(&mem_token, raw, 8);
        if (!buffer_data(mem_token)) return cl::kInvalidMemObject;
        arg.kind = "mem";
        arg.mem_token = mem_token;
        kernel->args[(int)index] = arg;
        return cl::kSuccess;
    }
    if (param.type == "float") {
        if (size != 4 || raw_size < 4) return cl::kInvalidArgSize;
        float f;
        std::memcpy(&f, raw, 4);
        arg.kind = "float";
        arg.f = f;
    } else if (param.type == "int" || param.type == "uint" ||
               param.type == "long" || param.type == "size_t") {
        if ((size != 4 && size != 8) || raw_size < size)
            return cl::kInvalidArgSize;
        if (size == 4) {
            int32_t v;
            std::memcpy(&v, raw, 4);
            arg.i = v;
        } else {
            int64_t v;
            std::memcpy(&v, raw, 8);
            arg.i = v;
        }
        arg.kind = param.type;
    } else {
        return cl::kInvalidArgValue;
    }
    kernel->args[(int)index] = arg;
    return cl::kSuccess;
}
int EmulatedOpenCLDevice::enqueue_ndrange(
    uint64_t kernel_token, const std::vector<uint64_t>& global_size,
    const std::optional<std::vector<uint64_t>>& global_offset,
    const std::optional<std::vector<uint64_t>>& local_size) {
    auto it = impl_->objects.find(kernel_token);
    if (it == impl_->objects.end() || !it->second.kernel)
        return cl::kInvalidKernel;
    auto kernel = it->second.kernel;
    const auto& params = kernel->defn->params;
    if (kernel->args.size() != params.size())
        return cl::kInvalidKernelArgs;
    size_t dims = global_size.size();
    if (dims < 1 || dims > 3 ||
        std::any_of(global_size.begin(), global_size.end(),
                    [](uint64_t s) { return s == 0; }))
        return cl::kInvalidGlobalWorkSize;
    __int128 total128 = 1;
    for (uint64_t s : global_size) total128 *= s;
    if (total128 > gpu_impl::kMaxWorkItems)
        return cl::kOutOfResources;
    uint64_t total = (uint64_t)total128;
    std::vector<uint64_t> offset =
        global_offset ? *global_offset : std::vector<uint64_t>(dims, 0);
    std::vector<gpu_impl::KernelArg> args;
    std::map<uint64_t, gpu_impl::Mem*> mem_by_token;
    for (size_t i = 0; i < params.size(); ++i) {
        const auto& arg = kernel->args.at((int)i);
        args.push_back(arg);
        if (params[i].ptr) {
            auto mit = impl_->objects.find(arg.mem_token);
            mem_by_token[arg.mem_token] =
                mit != impl_->objects.end() && mit->second.mem
                    ? mit->second.mem.get()
                    : nullptr;
        }
    }
    GpuDispatch record;
    record.kernel = kernel->name;
    record.global_size = global_size;
    record.global_offset = offset;
    record.local_size = local_size;
    record.work_items = total;
    record.executed = false;
    try {
        for (uint64_t n = 0; n < total; ++n) {
            std::vector<uint64_t> gid;
            uint64_t rem = n;
            for (size_t d = 0; d < dims; ++d) {
                gid.push_back(offset[d] + rem % global_size[d]);
                rem /= global_size[d];
            }
            gpu_impl::WorkItem(kernel->defn, args, mem_by_token, gid,
                               global_size, local_size)
                .run();
        }
    } catch (const KernelExecutionError& exc) {
        record.error = exc.what();
        dispatches.push_back(record);
        throw;
    } catch (const UnsupportedKernel& exc) {
        record.error = exc.what();
        dispatches.push_back(record);
        throw;
    }
    record.executed = true;
    dispatches.push_back(record);
    return cl::kSuccess;
}
EmulatedDeviceReport EmulatedOpenCLDevice::report() const {
    EmulatedDeviceReport r;
    r.framework = "OPENCL";
    r.emulated = true;
    r.real_gpu = false;
    r.imports_installed = imports_installed;
    r.registered_kernels = registered_kernels;
    r.dispatches = dispatches;
    r.build_failures = build_failures;
    r.live_objects = impl_->objects.size();
    return r;
}
void EmulatedOpenCLDevice::install(PeRuntime& runtime) {
    // Register cl* imports on a PeRuntime (before or after load;
    // register_import patches the IAT either way).  The keepalive
    // shared_ptr (when the device is shared-owned, as the host
    // holds it) mirrors Python closures keeping the device alive.
    std::shared_ptr<EmulatedOpenCLDevice> keep;
    try {
        keep = shared_from_this();
    } catch (const std::bad_weak_ptr&) {
    }
    PeRuntime* rt = &runtime;
    auto guest_cstr = [rt](uint64_t addr, size_t limit = 1 << 20) {
        // Chunked: guest memory is sparse, a single 1 MiB read
        // faults on the first unmapped page past the string.
        std::string out;
        if (!addr) return out;
        while (out.size() < limit) {
            std::vector<uint8_t> chunk;
            try {
                chunk = rt->cpu.read(addr + out.size(), 256);
            } catch (const GuestMemoryError&) {
                break;
            }
            auto nul = std::find(chunk.begin(), chunk.end(), 0);
            out.append((const char*)chunk.data(),
                       nul == chunk.end() ? chunk.size()
                                          : (size_t)(nul - chunk.begin()));
            if (nul != chunk.end()) break;
        }
        return out;
    };
    auto write_err = [rt](uint64_t err_ptr, int code) {
        if (err_ptr)
            rt->cpu.write_raw_int(err_ptr, (uint32_t)code, 4);
    };
    auto ret_code = [](int code, bool& has) -> int64_t {
        has = true;
        return (int64_t)(uint32_t)code;
    };
    std::map<std::string, X86::HostFn> table;
    auto on = [&](const std::string& names, X86::HostFn fn) {
        size_t start = 0;
        while (start < names.size()) {
            size_t sp = names.find(' ', start);
            table[names.substr(start, sp - start)] = fn;
            if (sp == std::string::npos) break;
            start = sp + 1;
        }
    };
    on("clGetPlatformIDs",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (num_entries, platforms*, num_platforms*)
           if (c.arg(0) && c.arg(1))
               rt->cpu.write_raw_int(c.arg(1), platform, 8);
           if (c.arg(2)) rt->cpu.write_raw_int(c.arg(2), 1, 4);
           return ret_code(cl::kSuccess, h);
       });
    on("clGetDeviceIDs",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (platform, type, num_entries, devices*, num_devices*)
           if (c.arg(2) && c.arg(3))
               rt->cpu.write_raw_int(c.arg(3), device, 8);
           if (c.arg(4)) rt->cpu.write_raw_int(c.arg(4), 1, 4);
           return ret_code(cl::kSuccess, h);
       });
    on("clCreateContext clCreateContextFromType",
       [this, keep, write_err](X86& c, bool& h) -> int64_t {
           // errcode_ret is arg 4 for FromType (Python combined
           // handler; mirrored).
           write_err(c.arg(4), cl::kSuccess);
           h = true;
           return (int64_t)context;
       });
    on("clCreateCommandQueue",
       [this, keep, write_err](X86& c, bool& h) -> int64_t {
           // (context, device, properties, errcode_ret*)
           write_err(c.arg(3), cl::kSuccess);
           h = true;
           return (int64_t)queue;
       });
    on("clCreateCommandQueueWithProperties",
       [this, keep, write_err](X86& c, bool& h) -> int64_t {
           // (context, device, properties*, errcode_ret*)
           write_err(c.arg(3), cl::kSuccess);
           h = true;
           return (int64_t)queue;
       });
    on("clCreateProgramWithSource",
       [this, keep, rt, guest_cstr, write_err](X86& c, bool& h)
           -> int64_t {
           // (context, count, strings**, lengths*, errcode*)
           uint64_t count = c.arg(1);
           uint64_t strings_pp = c.arg(2), lengths_p = c.arg(3);
           std::string source;
           for (uint64_t i = 0; i < std::min<uint64_t>(count, 64);
                ++i) {
               uint64_t ptr =
                   rt->cpu.read_raw_int(strings_pp + 8 * i, 8);
               uint64_t length = lengths_p
                   ? rt->cpu.read_raw_int(lengths_p + 8 * i, 8)
                   : 0;
               if (length) {
                   auto bytes = rt->cpu.read(ptr, (size_t)length);
                   source.append((const char*)bytes.data(),
                                 bytes.size());
               } else {
                   source += guest_cstr(ptr);
               }
           }
           auto [tok, code] = create_program(source);
           write_err(c.arg(4), code);
           h = true;
           return (int64_t)tok;
       });
    on("clBuildProgram",
       [this, keep, ret_code](X86& c, bool& h) -> int64_t {
           return ret_code(build_program(c.arg(0)), h);
       });
    on("clGetProgramBuildInfo",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (program, device, param, size, value*, size_ret*)
           std::string log = build_log(c.arg(0));
           bool known = impl_->objects.count(c.arg(0)) &&
                        impl_->objects[c.arg(0)].program != nullptr;
           std::string raw = log + '\0';
           if (c.arg(4) && c.arg(3))
               rt->cpu.write_raw(
                   c.arg(4), (const uint8_t*)raw.data(),
                   std::min<size_t>(raw.size(), (size_t)c.arg(3)));
           if (c.arg(5))
               rt->cpu.write_raw_int(c.arg(5), raw.size(), 8);
           return ret_code(known ? cl::kSuccess : cl::kInvalidProgram,
                           h);
       });
    on("clCreateKernel",
       [this, keep, guest_cstr, write_err](X86& c, bool& h)
           -> int64_t {
           auto [tok, code] = create_kernel(c.arg(0),
                                            guest_cstr(c.arg(1)));
           write_err(c.arg(2), code);
           h = true;
           return (int64_t)tok;
       });
    on("clCreateKernelsInProgram",
       [keep, ret_code](X86&, bool& h) -> int64_t {
           return ret_code(cl::kInvalidValue, h);
       });
    on("clSetKernelArg",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (kernel, index, size, value*)
           uint64_t size = c.arg(2);
           std::vector<uint8_t> raw;
           if (c.arg(3) && size)
               raw = rt->cpu.read(c.arg(3), (size_t)size);
           return ret_code(
               set_kernel_arg(c.arg(0), (uint32_t)c.arg(1), size,
                              raw.data(), raw.size()),
               h);
       });
    on("clCreateBuffer",
       [this, keep, rt, write_err](X86& c, bool& h) -> int64_t {
           // (context, flags, size, host_ptr, errcode*)
           uint64_t size = c.arg(2), host_ptr = c.arg(3);
           std::vector<uint8_t> host;
           const std::vector<uint8_t>* host_p = nullptr;
           if (host_ptr) {
               host = rt->cpu.read(host_ptr, (size_t)size);
               host_p = &host;
           }
           auto [tok, code] = create_buffer(size, c.arg(1), host_p);
           write_err(c.arg(4), code);
           h = true;
           return (int64_t)tok;
       });
    on("clEnqueueNDRangeKernel",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (queue, kernel, work_dim, global_offset*,
           //  global_size*, local_size*, num_events, wait*, event*)
           uint32_t dims = (uint32_t)c.arg(2);
           auto sizes = [&](uint64_t ptr)
               -> std::optional<std::vector<uint64_t>> {
               if (!ptr) return std::nullopt;
               std::vector<uint64_t> out;
               for (uint32_t i = 0; i < dims; ++i)
                   out.push_back(rt->cpu.read_raw_int(ptr + 8 * i, 8));
               return out;
           };
           int code;
           try {
               auto global = sizes(c.arg(4));
               code = enqueue_ndrange(
                   c.arg(1), global ? *global : std::vector<uint64_t>{},
                   sizes(c.arg(3)), sizes(c.arg(5)));
           } catch (const KernelExecutionError&) {
               // A real device would not fault the host call for
               // kernel UB; surface it as a dispatch error so the
               // guest sees failure instead of wrong pixels.
               code = cl::kOutOfResources;
           } catch (const UnsupportedKernel&) {
               code = cl::kOutOfResources;
           }
           if (c.arg(8))
               rt->cpu.write_raw_int(c.arg(8), token(), 8);
           return ret_code(code, h);
       });
    on("clEnqueueReadBuffer",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           auto* buf = buffer_data(c.arg(1));
           if (!buf) return ret_code(cl::kInvalidMemObject, h);
           uint64_t offset = c.arg(3), size = c.arg(4), ptr = c.arg(5);
           if (offset + size > buf->size())
               return ret_code(cl::kInvalidValue, h);
           rt->cpu.write_raw(ptr, buf->data() + offset, (size_t)size);
           return ret_code(cl::kSuccess, h);
       });
    on("clEnqueueWriteBuffer",
       [this, keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           auto* buf = buffer_data(c.arg(1));
           if (!buf) return ret_code(cl::kInvalidMemObject, h);
           uint64_t offset = c.arg(3), size = c.arg(4), ptr = c.arg(5);
           if (offset + size > buf->size())
               return ret_code(cl::kInvalidValue, h);
           auto bytes = rt->cpu.read(ptr, (size_t)size);
           std::memcpy(buf->data() + offset, bytes.data(),
                       bytes.size());
           return ret_code(cl::kSuccess, h);
       });
    on("clEnqueueCopyBuffer",
       [this, keep, ret_code](X86& c, bool& h) -> int64_t {
           auto* src = buffer_data(c.arg(1));
           auto* dst = buffer_data(c.arg(2));
           if (!src || !dst) return ret_code(cl::kInvalidMemObject, h);
           uint64_t so = c.arg(3), doff = c.arg(4), size = c.arg(5);
           if (so + size > src->size() || doff + size > dst->size())
               return ret_code(cl::kInvalidValue, h);
           std::memcpy(dst->data() + doff, src->data() + so,
                       (size_t)size);
           return ret_code(cl::kSuccess, h);
       });
    on("clFinish clFlush clWaitForEvents",
       [keep, ret_code](X86&, bool& h) -> int64_t {
           return ret_code(cl::kSuccess, h);
       });
    on("clReleaseMemObject clReleaseKernel clReleaseProgram "
       "clReleaseCommandQueue clReleaseContext clReleaseEvent "
       "clReleaseDevice",
       [this, keep, ret_code](X86& c, bool& h) -> int64_t {
           uint64_t tok = c.arg(0);
           if (tok == context || tok == queue || tok == device ||
               tok == platform)
               return ret_code(cl::kSuccess, h);  // device-owned
           return ret_code(release(tok), h);
       });
    on("clRetainMemObject clRetainKernel clRetainProgram "
       "clRetainCommandQueue clRetainContext clRetainEvent",
       [keep, ret_code](X86&, bool& h) -> int64_t {
           return ret_code(cl::kSuccess, h);
       });
    on("clGetDeviceInfo clGetPlatformInfo",
       [keep, rt, ret_code](X86& c, bool& h) -> int64_t {
           // (device/platform, param, size, value*, size_ret*)
           static const char kName[] =
               "Emulated OpenCL Device (hostemu subset)";
           size_t raw_size = sizeof(kName);  // includes NUL
           if (c.arg(3) && c.arg(2))
               rt->cpu.write_raw(
                   c.arg(3), (const uint8_t*)kName,
                   std::min<size_t>(raw_size, (size_t)c.arg(2)));
           if (c.arg(4)) rt->cpu.write_raw_int(c.arg(4), raw_size, 8);
           return ret_code(cl::kSuccess, h);
       });
    for (auto& kv : table) runtime.register_import(kv.first, kv.second);
    imports_installed = true;
}

// ---- WinAPI / CRT stubs (mirrors pe_runtime._build_stubs) ----
void PeRuntime::build_stubs() {
    auto& S = stubs_;
    auto ret = [](int64_t v) {
        return [v](X86&, bool& has) -> int64_t { has = true; return v; };
    };
    auto setret = [](uint64_t v, bool& has) { has = true; return (int64_t)v; };
    (void)setret;
    // allocation
    S["malloc"] = [this](X86& c, bool& h) { h = true; return (int64_t)alloc(c.arg(0)); };
    S["calloc"] = [this](X86& c, bool& h) { h = true; return (int64_t)alloc(c.arg(0) * c.arg(1)); };
    S["realloc"] = [this](X86& c, bool& h) {
        h = true;
        uint64_t old = c.arg(0), size = c.arg(1);
        if (!size) { free_mem(old); return (int64_t)0; }
        uint64_t addr = alloc(size);
        if (old) {
            auto it = alloc_sizes_.find(old);
            uint64_t n = it == alloc_sizes_.end() ? size : std::min(size, it->second);
            auto bytes = cpu.read(old, n);
            cpu.write(addr, bytes.data(), n);
            free_mem(old);
        }
        return (int64_t)addr;
    };
    S["free"] = [this](X86& c, bool& h) { free_mem(c.arg(0)); h = true; return 0; };
    S["_msize"] = [this](X86& c, bool& h) {
        h = true;
        auto it = alloc_sizes_.find(c.arg(0));
        return (int64_t)(it == alloc_sizes_.end() ? 0 : it->second);
    };
    S["_aligned_malloc"] = S["malloc"];
    S["_aligned_free"] = S["free"];
    S["_aligned_msize"] = S["_msize"];
    S["HeapAlloc"] = [this](X86& c, bool& h) { h = true; return (int64_t)alloc(c.arg(2)); };
    S["HeapFree"] = [this](X86& c, bool& h) { free_mem(c.arg(2)); h = true; return 1; };
    S["HeapReAlloc"] = [this](X86& c, bool& h) {
        h = true;
        uint64_t old = c.arg(2), size = c.arg(3);
        uint64_t addr = alloc(size);
        if (old) {
            auto it = alloc_sizes_.find(old);
            uint64_t n = it == alloc_sizes_.end()
                             ? size : std::min(size, it->second);
            auto bytes = cpu.read(old, n);
            cpu.write(addr, bytes.data(), bytes.size());
            free_mem(old);
        }
        return (int64_t)addr;
    };
    S["HeapSize"] = [this](X86& c, bool& h) {

        h = true;
        auto it = alloc_sizes_.find(c.arg(2));
        return (int64_t)(it == alloc_sizes_.end() ? -1 : (int64_t)it->second);
    };
    S["GetProcessHeap"] = ret(0x1000);
    S["HeapCreate"] = ret(0x1000);
    S["HeapDestroy"] = ret(1);
    S["VirtualAlloc"] = [this](X86& c, bool& h) { h = true; return (int64_t)alloc(c.arg(1)); };
    S["VirtualFree"] = ret(1);
    S["VirtualProtect"] = [this](X86& c, bool& h) {
        if (c.arg(3)) cpu.write_raw_int(c.arg(3), 0x40, 4);
        h = true; return 1;
    };
    S["VirtualQuery"] = ret(0);
    // memory / strings
    auto memcpy_impl = [this](X86& c, bool& h) {
        uint64_t dst = c.arg(0), src = c.arg(1), n = c.arg(2);
        auto bytes = cpu.read(src, n);
        cpu.write(dst, bytes.data(), n);
        h = true; return (int64_t)dst;
    };
    S["memcpy"] = memcpy_impl;
    S["memmove"] = memcpy_impl;
    S["memset"] = [this](X86& c, bool& h) {
        std::vector<uint8_t> b(c.arg(2), (uint8_t)c.arg(1));
        cpu.write(c.arg(0), b.data(), b.size());
        h = true; return (int64_t)c.arg(0);
    };
    S["memcmp"] = [this](X86& c, bool& h) {
        auto a = cpu.read(c.arg(0), c.arg(2)), b = cpu.read(c.arg(1), c.arg(2));
        h = true;
        return (int64_t)std::memcmp(a.data(), b.data(), c.arg(2));
    };
    S["memchr"] = [this](X86& c, bool& h) {
        h = true;
        for (uint64_t i = 0; i < c.arg(2); ++i)
            if (cpu.read_raw_int(c.arg(0) + i, 1) == (c.arg(1) & 0xFF))
                return (int64_t)(c.arg(0) + i);
        return (int64_t)0;
    };
    S["strlen"] = [this](X86& c, bool& h) { h = true; return (int64_t)cstr(c.arg(0), 1 << 20).size(); };
    S["wcslen"] = [this](X86& c, bool& h) {
        h = true;
        uint64_t n = 0;
        while (cpu.read_raw_int(c.arg(0) + 2 * n, 2)) ++n;
        return (int64_t)n;
    };
    auto strcpy_impl = [this](X86& c, bool& h) {
        std::string s = cstr(c.arg(1), 1 << 20);
        cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)c.arg(0);
    };
    S["strcpy"] = strcpy_impl;
    // Secure CRT: strcpy_s(dst, dst_size, src) and
    // strncpy_s(dst, dst_size, src, count).  strncpy_s was
    // missing entirely, so a guest copying parameter names with
    // it (MSX1PaletteQuantizer PF_ADD_PARAM) got empty names;
    // strcpy_s read the size argument as the source pointer.
    auto strcpy_s_impl = [this](X86& c, bool& h) {
        uint64_t dst = c.arg(0), dst_size = c.arg(1);
        if (!dst || !dst_size) { h = true; return (int64_t)22; }
        std::string s = cstr(c.arg(2), 1 << 20);
        if (s.size() > dst_size - 1) s.resize(dst_size - 1);
        cpu.write(dst, (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)0;
    };
    S["strcpy_s"] = strcpy_s_impl;
    S["strncpy_s"] = [this](X86& c, bool& h) {
        uint64_t dst = c.arg(0), dst_size = c.arg(1), count = c.arg(3);
        if (!dst || !dst_size) { h = true; return (int64_t)22; }
        std::string s = cstr(c.arg(2), 1 << 20);
        if (s.size() > count) s.resize(count);
        if (s.size() > dst_size - 1) s.resize(dst_size - 1);
        cpu.write(dst, (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)0;
    };
    S["strncpy"] = [this](X86& c, bool& h) {
        std::string s = cstr(c.arg(1), 1 << 20);
        uint64_t n = c.arg(2);
        std::vector<uint8_t> b(n, 0);
        std::memcpy(b.data(), s.data(), std::min<uint64_t>(n, s.size()));
        cpu.write(c.arg(0), b.data(), n);
        h = true; return (int64_t)c.arg(0);
    };
    S["strcat"] = [this](X86& c, bool& h) {
        std::string s = cstr(c.arg(0)) + cstr(c.arg(1));
        cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)c.arg(0);
    };
    auto strcmp_impl = [this](X86& c, bool& h) {
        std::string a = cstr(c.arg(0)), b = cstr(c.arg(1));
        h = true;
        return (int64_t)((a > b) - (a < b));
    };
    S["strcmp"] = strcmp_impl;
    S["strncmp"] = [this](X86& c, bool& h) {
        std::string a = cstr(c.arg(0)).substr(0, c.arg(2));
        std::string b = cstr(c.arg(1)).substr(0, c.arg(2));
        h = true;
        return (int64_t)((a > b) - (a < b));
    };
    S["strchr"] = [this](X86& c, bool& h) {
        h = true;
        std::string s = cstr(c.arg(0));
        size_t p = s.find((char)c.arg(1));
        return p == std::string::npos ? 0 : (int64_t)(c.arg(0) + p);
    };
    S["strstr"] = [this](X86& c, bool& h) {
        h = true;
        std::string s = cstr(c.arg(0)), n = cstr(c.arg(1));
        size_t p = s.find(n);
        return p == std::string::npos ? 0 : (int64_t)(c.arg(0) + p);
    };
    S["strtol"] = [this](X86& c, bool& h) {
        std::string s = cstr(c.arg(0));
        char* end = nullptr;
        long v = std::strtol(s.c_str(), &end, (int)c.arg(2));
        if (c.arg(1)) cpu.write_raw_int(c.arg(1), c.arg(0) + (end - s.c_str()), 8);
        h = true; return (int64_t)v;
    };
    S["atoi"] = [this](X86& c, bool& h) { h = true; return (int64_t)std::atoi(cstr(c.arg(0)).c_str()); };
    S["atof"] = [this](X86& c, bool& h) {
        c.set_return_f64(std::atof(cstr(c.arg(0)).c_str()));
        h = false; return 0;
    };
    S["strtod"] = [this](X86& c, bool& h) {
        std::string s = cstr(c.arg(0));
        char* end = nullptr;
        double v = std::strtod(s.c_str(), &end);
        if (c.arg(1)) cpu.write_raw_int(c.arg(1), c.arg(0) + (end - s.c_str()), 8);
        c.set_return_f64(v);
        h = false; return 0;
    };
    S["qsort"] = [this](X86& c, bool& h) {
        uint64_t base = c.arg(0), n = c.arg(1), size = c.arg(2), cmp = c.arg(3);
        std::vector<std::vector<uint8_t>> items;
        for (uint64_t i = 0; i < n; ++i) items.push_back(cpu.read(base + i * size, size));
        uint64_t tmp_a = alloc(size), tmp_b = alloc(size);
        std::sort(items.begin(), items.end(),
                  [&](const std::vector<uint8_t>& a, const std::vector<uint8_t>& b) {
                      cpu.write(tmp_a, a.data(), size);
                      cpu.write(tmp_b, b.data(), size);
                      return (int32_t)call_guest(cmp, {tmp_a, tmp_b}) < 0;
                  });
        for (uint64_t i = 0; i < n; ++i)
            cpu.write(base + i * size, items[i].data(), size);
        h = true; return 0;
    };
    S["bsearch"] = [this](X86& c, bool& h) {
        uint64_t key = c.arg(0), base = c.arg(1), n = c.arg(2), size = c.arg(3),
                 cmp = c.arg(4);
        h = true;
        for (uint64_t i = 0; i < n; ++i)
            if ((int32_t)call_guest(cmp, {key, base + i * size}) == 0)
                return (int64_t)(base + i * size);
        return (int64_t)0;
    };
    // printf family
    S["sprintf"] = [this](X86& c, bool& h) {
        std::string s = format_guest(cstr(c.arg(1)), c, 2);
        cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)s.size();
    };
    S["snprintf"] = [this](X86& c, bool& h) {
        std::string s = format_guest(cstr(c.arg(2)), c, 3);
        uint64_t cap = c.arg(1);
        if (cap) {
            size_t n = std::min<size_t>(s.size(), cap - 1);
            cpu.write(c.arg(0), (const uint8_t*)s.data(), n);
            cpu.write_raw_int(c.arg(0) + n, 0, 1);
        }
        h = true; return (int64_t)s.size();
    };
    S["_snprintf"] = S["snprintf"];
    S["vsnprintf"] = S["snprintf"];
    S["printf"] = [this](X86& c, bool& h) {
        std::string s = format_guest(cstr(c.arg(0)), c, 1);
        debug_output.push_back(s);
        h = true; return (int64_t)s.size();
    };
    S["fprintf"] = [this](X86& c, bool& h) {
        std::string s = format_guest(cstr(c.arg(1)), c, 2);
        debug_output.push_back(s);
        h = true; return (int64_t)s.size();
    };
    S["puts"] = [this](X86& c, bool& h) {
        debug_output.push_back(cstr(c.arg(0)));
        h = true; return 0;
    };
    S["fputs"] = S["puts"];
    S["putchar"] = ret(0);
    S["fflush"] = ret(0);
    S["fopen"] = ret(0);
    S["fclose"] = ret(0);
    S["fread"] = ret(0);
    S["fwrite"] = [](X86& c, bool& h) { h = true; return (int64_t)c.arg(2); };
    S["__iob_func"] = [this](X86&, bool& h) { h = true; return (int64_t)alloc(256); };
    S["_errno"] = [this](X86&, bool& h) { h = true; return (int64_t)alloc(4); };
    S["__errno"] = S["_errno"];
    // math
    auto math1 = [](double (*fn)(double)) {
        return [fn](X86& c, bool& h) {
            c.set_return_f64(fn(c.arg_f64(0)));
            h = false; return (int64_t)0;
        };
    };
    auto math1f = [](double (*fn)(double)) {
        return [fn](X86& c, bool& h) {
            c.set_return_f32((float)fn(c.arg_f32(0)));
            h = false; return (int64_t)0;
        };
    };
    auto math2 = [](double (*fn)(double, double)) {
        return [fn](X86& c, bool& h) {
            c.set_return_f64(fn(c.arg_f64(0), c.arg_f64(1)));
            h = false; return (int64_t)0;
        };
    };
    auto math2f = [](double (*fn)(double, double)) {
        return [fn](X86& c, bool& h) {
            c.set_return_f32((float)fn(c.arg_f32(0), c.arg_f32(1)));
            h = false; return (int64_t)0;
        };
    };
    using D1 = double (*)(double);
    using D2 = double (*)(double, double);
    const std::pair<const char*, D1> m1[] = {
        {"sin", std::sin}, {"cos", std::cos}, {"tan", std::tan},
        {"asin", std::asin}, {"acos", std::acos}, {"atan", std::atan},
        {"sinh", std::sinh}, {"cosh", std::cosh}, {"tanh", std::tanh},
        {"exp", std::exp}, {"exp2", std::exp2}, {"log", std::log},
        {"log2", std::log2}, {"log10", std::log10}, {"sqrt", std::sqrt},
        {"fabs", std::fabs}, {"floor", std::floor}, {"ceil", std::ceil},
        {"round", std::round}, {"trunc", std::trunc}, {"rint", std::nearbyint},
        {"cbrt", std::cbrt}, {"erf", std::erf}, {"tgamma", std::tgamma},
    };
    for (auto& kv : m1) {
        S[kv.first] = math1(kv.second);
        S[std::string(kv.first) + "f"] = math1f(kv.second);
    }
    const std::pair<const char*, D2> m2[] = {
        {"pow", std::pow}, {"atan2", std::atan2}, {"fmod", std::fmod},
        {"hypot", std::hypot}, {"fmin", std::fmin}, {"fmax", std::fmax},
        {"copysign", std::copysign},
    };
    for (auto& kv : m2) {
        S[kv.first] = math2(kv.second);
        S[std::string(kv.first) + "f"] = math2f(kv.second);
    }
    S["ldexp"] = [](X86& c, bool& h) {
        c.set_return_f64(std::ldexp(c.arg_f64(0), s32(c.arg(1))));
        h = false; return (int64_t)0;
    };
    S["frexp"] = [this](X86& c, bool& h) {
        int e;
        double m = std::frexp(c.arg_f64(0), &e);
        if (c.arg(1)) cpu.write_raw_int(c.arg(1), (uint32_t)e, 4);
        c.set_return_f64(m);
        h = false; return (int64_t)0;
    };
    S["modf"] = [this](X86& c, bool& h) {
        double ip;
        double frac = std::modf(c.arg_f64(0), &ip);
        if (c.arg(1)) cpu.write_raw_int(c.arg(1), bits64(ip), 8);
        c.set_return_f64(frac);
        h = false; return (int64_t)0;
    };
    S["abs"] = [](X86& c, bool& h) { h = true; return (int64_t)std::abs(s32(c.arg(0))); };
    S["labs"] = S["abs"];
    S["rand"] = [this](X86&, bool& h) {
        rand_state_ = rand_state_ * 214013 + 2531011;
        h = true;
        return (int64_t)((rand_state_ >> 16) & 0x7FFF);
    };
    S["srand"] = [this](X86& c, bool& h) { rand_state_ = (uint32_t)c.arg(0); h = true; return 0; };
    S["time"] = [this](X86& c, bool& h) {
        int64_t t = std::chrono::duration_cast<std::chrono::seconds>(
                        std::chrono::system_clock::now().time_since_epoch()).count();
        if (c.arg(0)) cpu.write_raw_int(c.arg(0), (uint64_t)t, 8);
        h = true; return t;
    };
    S["clock"] = [](X86&, bool& h) { h = true; return (int64_t)0; };
    S["exit"] = [](X86& c, bool&) -> int64_t { throw GuestExit(s32(c.arg(0))); };
    S["_exit"] = S["exit"];
    S["abort"] = [](X86&, bool&) -> int64_t { throw GuestExit(3); };
    S["atexit"] = [this](X86& c, bool& h) { atexit_.push_back(c.arg(0)); h = true; return 0; };
    S["_crt_atexit"] = S["atexit"];
    S["_onexit"] = S["__dllonexit"] = [this](X86& c, bool& h) {
        atexit_.push_back(c.arg(0));
        h = true; return (int64_t)c.arg(0);
    };
    S["_register_thread_local_exe_atexit_callback"] = S["atexit"];
    // UCRT onexit table + misc (MSX1PaletteQuantizer imports).
    S["_initialize_onexit_table"] = [this](X86& c, bool& h) {
        if (c.arg(0)) cpu.write(c.arg(0), std::vector<uint8_t>(24, 0).data(), 24);
        h = true; return 0;
    };
    S["_register_onexit_function"] = [this](X86& c, bool& h) {
        atexit_.push_back(c.arg(1));
        h = true; return 0;
    };
    S["_execute_onexit_table"] = [this](X86&, bool& h) {
        run_atexit();
        h = true; return 0;
    };
    S["_cexit"] = S["_execute_onexit_table"];
    S["DisableThreadLibraryCalls"] = ret(1);
    S["__std_type_info_destroy_list"] = ret(0);
    S["_seh_filter_dll"] = ret(0);  // EXCEPTION_CONTINUE_SEARCH
    S["?_Random_device@std@@YAIXZ"] = [this](X86&, bool& h) {
        static uint32_t state = 0x9E3779B9u;
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        h = true; return (int64_t)state;
    };
    S["__stdio_common_vsprintf"] = [this](X86& c, bool& h) {
        // (options, buffer, count, format, locale, va_list)
        std::string s = format_guest_va(cstr(c.arg(3)), c.arg(5));
        uint64_t cap = c.arg(2);
        if (cap && s.size() > cap - 1) s.resize(cap - 1);
        cpu.write(c.arg(1), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true; return (int64_t)s.size();
    };
    S["_initterm"] = [this](X86& c, bool& h) {
        for (uint64_t at = c.arg(0); at < c.arg(1); at += 8) {
            uint64_t fn = cpu.read_int(at, 8);
            if (fn) call_guest(fn, {});
        }
        h = true; return 0;
    };
    S["_initterm_e"] = [this](X86& c, bool& h) {
        for (uint64_t at = c.arg(0); at < c.arg(1); at += 8) {
            uint64_t fn = cpu.read_int(at, 8);
            if (fn) {
                uint64_t result = call_guest(fn, {}) & 0xFFFFFFFFull;
                if (result) { h = true; return (int64_t)result; }
            }
        }
        h = true; return (int64_t)0;
    };
    S["_Init_thread_header"] = [this](X86& c, bool& h) {
        uint64_t guard = c.arg(0);
        auto it = init_thread_state_.find(guard);
        if (it != init_thread_state_.end() && it->second == "done") {
            cpu.write_raw_int(guard, 0xFFFFFFFFull, 4);
        } else {
            init_thread_state_[guard] = "building";
            cpu.write_raw_int(guard, 0xFFFFFFFFull, 4);
        }
        h = true; return 0;
    };
    S["_Init_thread_footer"] = [this](X86& c, bool& h) {
        init_thread_state_[c.arg(0)] = "done";
        cpu.write_raw_int(c.arg(0), 0xFFFFFFFFull, 4);
        h = true; return 0;
    };
    S["_Init_thread_abort"] = [this](X86& c, bool& h) {
        init_thread_state_.erase(c.arg(0));
        cpu.write_raw_int(c.arg(0), 0, 4);
        h = true; return 0;
    };
    // setjmp/longjmp: buffer holds rip/rsp/regs snapshot
    S["setjmp"] = S["_setjmp"] = [this](X86& c, bool& h) {
        uint64_t buf = c.arg(0);
        uint64_t ret_addr = cpu.read_raw_int(c.reg[4], 8);
        cpu.write_raw_int(buf + 0, ret_addr, 8);
        cpu.write_raw_int(buf + 8, c.reg[4] + 8, 8);
        for (int i = 0; i < 16; ++i)
            cpu.write_raw_int(buf + 16 + 8 * i, c.reg[i], 8);
        h = true; return 0;
    };
    S["longjmp"] = [this](X86& c, bool& h) {
        uint64_t buf = c.arg(0);
        int val = s32(c.arg(1)) ? s32(c.arg(1)) : 1;
        for (int i = 0; i < 16; ++i)
            c.reg[i] = cpu.read_raw_int(buf + 16 + 8 * i, 8);
        c.reg[4] = cpu.read_raw_int(buf + 8, 8);
        c.reg[0] = val;
        // trampoline return pops [rsp]; arrange it to land at saved rip
        c.reg[4] -= 8;
        cpu.write_raw_int(c.reg[4], cpu.read_raw_int(buf + 0, 8), 8);
        h = false; return (int64_t)0;
    };
    // WinAPI misc
    S["GetLastError"] = [this](X86&, bool& h) { h = true; return (int64_t)last_error_; };
    S["SetLastError"] = [this](X86& c, bool& h) { last_error_ = (uint32_t)c.arg(0); h = true; return 0; };
    S["GetCurrentProcessId"] = ret(1);
    S["GetCurrentThreadId"] = ret(1);
    S["GetCurrentProcess"] = ret(-1);
    S["GetCurrentThread"] = ret(-2);
    S["Sleep"] = ret(0);
    S["GetTickCount"] = ret(0);
    S["GetTickCount64"] = ret(0);
    S["QueryPerformanceCounter"] = [this](X86& c, bool& h) {
        qpc_ += 1000;
        if (c.arg(0)) cpu.write_raw_int(c.arg(0), qpc_, 8);
        h = true; return 1;
    };
    S["QueryPerformanceFrequency"] = [this](X86& c, bool& h) {
        if (c.arg(0)) cpu.write_raw_int(c.arg(0), 10000000, 8);
        h = true; return 1;
    };
    S["GetSystemInfo"] = [this](X86& c, bool& h) {
        uint64_t p = c.arg(0);
        if (p) {
            std::vector<uint8_t> z(48, 0);
            cpu.write(p, z.data(), 48);
            cpu.write_raw_int(p + 0, 9, 2);       // AMD64
            cpu.write_raw_int(p + 4, 0x1000, 4);  // page size
            cpu.write_raw_int(p + 32, 1, 4);      // processors
        }
        h = true; return 0;
    };
    S["GetModuleHandleA"] = [this](X86&, bool& h) {
        h = true; return (int64_t)load_base;
    };
    S["GetModuleHandleW"] = S["GetModuleHandleA"];
    S["GetModuleFileNameA"] = [this](X86& c, bool& h) {
        std::string s = "C:\\ae\\plugin.aex";
        uint64_t cap = c.arg(2);
        size_t n = std::min<size_t>(s.size(), cap ? cap - 1 : 0);
        if (c.arg(1) && cap) {
            cpu.write(c.arg(1), (const uint8_t*)s.data(), n);
            cpu.write_raw_int(c.arg(1) + n, 0, 1);
        }
        h = true; return (int64_t)n;
    };
    S["GetModuleFileNameW"] = [this](X86& c, bool& h) {
        std::string s = "C:\\ae\\plugin.aex";
        uint64_t cap = c.arg(2);
        size_t n = std::min<size_t>(s.size(), cap ? cap - 1 : 0);
        if (c.arg(1) && cap) {
            for (size_t i = 0; i < n; ++i)
                cpu.write_raw_int(c.arg(1) + 2 * i, (uint8_t)s[i], 2);
            cpu.write_raw_int(c.arg(1) + 2 * n, 0, 2);
        }
        h = true; return (int64_t)n;
    };
    S["LoadLibraryA"] = ret(0x00007F5000000000ll);
    S["LoadLibraryW"] = S["LoadLibraryA"];
    S["FreeLibrary"] = ret(1);
    S["GetProcAddress"] = [this](X86& c, bool& h) {
        h = true;
        if (c.arg(1) < 0x10000) return (int64_t)0;
        std::string name = cstr(c.arg(1));
        auto it = stubs_.find(name);
        if (it == stubs_.end() && !name.empty() && name[0] == '_')
            it = stubs_.find(name.substr(1));
        if (it == stubs_.end()) {
            missing_imports.push_back("GetProcAddress!" + name);
            return (int64_t)0;
        }
        return (int64_t)register_host("dyn!" + name, it->second);
    };
    S["OutputDebugStringA"] = [this](X86& c, bool& h) {
        debug_output.push_back(cstr(c.arg(0)));
        h = true; return 0;
    };
    S["OutputDebugStringW"] = [this](X86& c, bool& h) {
        debug_output.push_back(wcstr(c.arg(0)));
        h = true; return 0;
    };
    S["IsDebuggerPresent"] = ret(0);
    // SEH / C++ exceptions (seh.py + pe_runtime.py): real dispatch
    // over .pdata, host language handlers, vectored handlers.
    S["RaiseException"] = [this](X86& c, bool&) -> int64_t {
        raise_exception_stub(c);
    };
    S["_CxxThrowException"] = [this](X86& c, bool&) -> int64_t {
        cxx_throw_exception_stub(c);
    };
    S["__C_specific_handler"] = [this](X86& c, bool& h) {
        h = true; return (int64_t)c_specific_handler(c);
    };
    S["__CxxFrameHandler3"] = [this](X86& c, bool& h) {
        h = true; return (int64_t)cxx_frame_handler3(c);
    };
    S["__CxxFrameHandler4"] = [this](X86& c, bool& h) {
        h = true; return (int64_t)cxx_frame_handler4(c);
    };
    S["__GSHandlerCheck"] = S["__C_specific_handler"];
    S["__GSHandlerCheck_SEH"] = S["__GSHandlerCheck"];
    S["__GSHandlerCheck_EH"] = S["__CxxFrameHandler3"];
    S["__GSHandlerCheck_EH4"] = S["__CxxFrameHandler4"];
    S["SetUnhandledExceptionFilter"] = [this](X86& c, bool& h) {
        uint64_t prev = unhandled_filter_;
        unhandled_filter_ = c.arg(0);
        h = true; return (int64_t)prev;
    };
    auto add_vectored = [this](bool cont) {
        return [this, cont](X86& c, bool& h) {
            h = true;
            return (int64_t)dispatcher.add_vectored_handler(
                c.arg(0), c.arg(1), cont);
        };
    };
    auto remove_vectored = [this](bool cont) {
        return [this, cont](X86& c, bool& h) {
            h = true;
            return (int64_t)dispatcher.remove_vectored_handler(
                c.arg(0), cont);
        };
    };
    S["AddVectoredExceptionHandler"] = add_vectored(false);
    S["RtlAddVectoredExceptionHandler"] =
        S["AddVectoredExceptionHandler"];
    S["RemoveVectoredExceptionHandler"] = remove_vectored(false);
    S["RtlRemoveVectoredExceptionHandler"] =
        S["RemoveVectoredExceptionHandler"];
    S["AddVectoredContinueHandler"] = add_vectored(true);
    S["RtlAddVectoredContinueHandler"] =
        S["AddVectoredContinueHandler"];
    S["RemoveVectoredContinueHandler"] = remove_vectored(true);
    S["RtlRemoveVectoredContinueHandler"] =
        S["RemoveVectoredContinueHandler"];
    S["RtlCaptureContext"] = [this](X86& c, bool& h) {
        rtl_capture_context(c);
        h = true; return 0;
    };
    S["RtlLookupFunctionEntry"] = [this](X86& c, bool& h) {
        h = true; return (int64_t)rtl_lookup_function_entry(c);
    };
    S["RtlVirtualUnwind"] = [this](X86& c, bool& h) {
        h = true; return (int64_t)rtl_virtual_unwind(c);
    };
    S["RtlUnwindEx"] = [this](X86& c, bool&) -> int64_t {
        rtl_unwind_ex(c);
    };
    S["RtlUnwind"] = S["RtlUnwindEx"];
    for (const char* n : {"__security_init_cookie",
                          "_set_app_type", "__setusermatherr", "_configure_narrow_argv",
                          "_initialize_narrow_environment", "_initialize_onexit_table",
                          "_register_onexit_function", "_cexit",
                          "_c_exit", "__p__commode", "__p__fmode", "_set_fmode",
                          "_get_initial_narrow_environment", "__acrt_iob_func",
                          "__stdio_common_vfprintf", "__stdio_common_vsprintf",
                          "__stdio_common_vsnprintf_s", "_invalid_parameter_noinfo",
                          "_invalid_parameter_noinfo_noreturn", "terminate",
                          "__std_terminate", "_purecall", "_amsg_exit",
                          "__security_check_cookie",
                          "_guard_check_icall", "_guard_dispatch_icall"})
        if (!S.count(n)) S[n] = ret(0);
    // sync / TLS / interlocked
    S["CreateMutexA"] = ret(0x1001);
    S["CreateMutexW"] = ret(0x1001);
    S["CreateEventA"] = ret(0x1002);
    S["CreateEventW"] = ret(0x1002);
    S["SetEvent"] = ret(1);
    S["ResetEvent"] = ret(1);
    S["WaitForSingleObject"] = ret(0);
    S["WaitForMultipleObjects"] = ret(0);
    S["CloseHandle"] = ret(1);
    S["CreateThread"] = ret(0x1003);
    S["_beginthreadex"] = ret(0x1003);
    S["GetThreadPriority"] = ret(0);
    S["SetThreadPriority"] = ret(1);
    S["InitializeCriticalSection"] = ret(0);
    S["InitializeCriticalSectionEx"] = ret(1);
    S["EnterCriticalSection"] = ret(0);
    S["LeaveCriticalSection"] = ret(0);
    S["DeleteCriticalSection"] = ret(0);
    S["TryEnterCriticalSection"] = ret(1);
    S["InitializeSRWLock"] = ret(0);
    S["AcquireSRWLockExclusive"] = ret(0);
    S["ReleaseSRWLockExclusive"] = ret(0);
    S["AcquireSRWLockShared"] = ret(0);
    S["ReleaseSRWLockShared"] = ret(0);
    S["TlsAlloc"] = [this](X86&, bool& h) { h = true; return (int64_t)tls_next_++; };
    S["TlsFree"] = ret(1);
    S["TlsGetValue"] = [this](X86& c, bool& h) {
        h = true;
        auto it = tls_.find(c.arg(0));
        return (int64_t)(it == tls_.end() ? 0 : it->second);
    };
    S["TlsSetValue"] = [this](X86& c, bool& h) {
        tls_[c.arg(0)] = c.arg(1);
        if (c.arg(0) < 64)
            cpu.write_raw_int(tls_slots_ + 8 * c.arg(0), c.arg(1), 8);
        h = true; return 1;
    };
    S["FlsAlloc"] = S["TlsAlloc"];
    S["FlsGetValue"] = S["TlsGetValue"];
    S["FlsSetValue"] = S["TlsSetValue"];
    S["FlsFree"] = ret(1);
    auto interlocked = [this](int kind) {
        return [this, kind](X86& c, bool& h) {
            int32_t cur = s32(cpu.read_raw_int(c.arg(0), 4));
            int32_t v = s32(c.arg(1)), nw = cur;
            if (kind == 0) nw = cur + 1;
            else if (kind == 1) nw = cur - 1;
            else if (kind == 2) nw = v;
            else nw = cur + v;
            cpu.write_raw_int(c.arg(0), (uint32_t)nw, 4);
            h = true;
            return (int64_t)(uint32_t)cur;
        };
    };
    S["InterlockedIncrement"] = interlocked(0);
    S["InterlockedDecrement"] = interlocked(1);
    S["InterlockedExchange"] = interlocked(2);
    S["InterlockedExchangeAdd"] = interlocked(3);
    S["InterlockedCompareExchange"] = [this](X86& c, bool& h) {
        int32_t cur = s32(cpu.read_raw_int(c.arg(0), 4));
        if (cur == s32(c.arg(2)))
            cpu.write_raw_int(c.arg(0), (uint32_t)s32(c.arg(1)), 4);
        h = true;
        return (int64_t)(uint32_t)cur;
    };
    S["InterlockedFlushSList"] = ret(0);
    // files / registry / UI: honest failure values
    S["CreateFileA"] = ret(-1);
    S["CreateFileW"] = ret(-1);
    S["ReadFile"] = ret(0);
    S["WriteFile"] = ret(0);
    S["GetFileSize"] = ret(0xFFFFFFFF);
    S["GetFileSizeEx"] = ret(0);
    S["SetFilePointer"] = ret(0xFFFFFFFF);
    S["SetFilePointerEx"] = ret(0);
    S["GetFileAttributesA"] = ret(0xFFFFFFFF);
    S["GetFileAttributesW"] = ret(0xFFFFFFFF);
    S["DeleteFileA"] = ret(0);
    S["FindFirstFileA"] = ret(-1);
    S["FindNextFileA"] = ret(0);
    S["FindClose"] = ret(1);
    S["RegOpenKeyExA"] = ret(2);
    S["RegOpenKeyExW"] = ret(2);
    S["RegQueryValueExA"] = ret(2);
    S["RegQueryValueExW"] = ret(2);
    S["RegCloseKey"] = ret(0);
    S["MessageBoxA"] = ret(1);
    S["MessageBoxW"] = ret(1);
    S["GetActiveWindow"] = ret(0);
    S["GetForegroundWindow"] = ret(0);
    S["GetDesktopWindow"] = ret(0);
    S["GetDC"] = ret(0);
    S["ReleaseDC"] = ret(1);
    S["FormatMessageA"] = ret(0);
    S["FormatMessageW"] = ret(0);
    S["MultiByteToWideChar"] = [this](X86& c, bool& h) {
        // (cp, flags, src, src_len, dst, dst_cap); src_len<0 means
        // NUL-terminated and the terminator is converted too.
        int64_t n = s32(c.arg(3)), cap = s32(c.arg(5));
        std::vector<uint8_t> raw;
        if (n >= 0) {
            for (int64_t i = 0; i < n; ++i)
                raw.push_back((uint8_t)cpu.read_raw_int(c.arg(2) + i, 1));
        } else {
            std::string s = cstr(c.arg(2));
            raw.assign(s.begin(), s.end());
            raw.push_back(0);
        }
        // CP1252 undefined bytes fail with MB_ERR_INVALID_CHARS.
        static const uint16_t kCp1252Hi[32] = {
            0x20AC, 0, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021,
            0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0, 0x017D, 0,
            0, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014,
            0x02DC, 0x2122, 0x0161, 0x203A, 0x0153, 0, 0x017E, 0x0178};
        std::vector<uint16_t> wide;
        for (uint8_t b : raw) {
            uint16_t w = b < 0x80 || b >= 0xA0 ? b : kCp1252Hi[b - 0x80];
            if (!w && b) {
                if (c.arg(1) & 1) { h = true; return (int64_t)0; }
                w = 0xFFFD;
            }
            wide.push_back(w);
        }
        int64_t need = (int64_t)wide.size();
        if (c.arg(4) && cap > 0) {
            int64_t count = std::min(need, cap);
            for (int64_t i = 0; i < count; ++i)
                cpu.write_raw_int(c.arg(4) + 2 * i, wide[i], 2);
            h = true; return count;
        }
        h = true; return need;
    };
    S["WideCharToMultiByte"] = [this](X86& c, bool& h) {
        int64_t n = s32(c.arg(3)), cap = s32(c.arg(5));
        std::string s;
        if (n >= 0) {
            for (int64_t i = 0; i < n; ++i) {
                uint16_t ch = (uint16_t)cpu.read_raw_int(c.arg(2) + 2 * i, 2);
                s += ch < 0x80 ? (char)ch : '?';
            }
        } else {
            s = wcstr(c.arg(2));
        }
        int64_t need = (int64_t)s.size() + (n < 0 ? 1 : 0);
        if (c.arg(4) && cap > 0) {
            int64_t count = std::min(need, cap);
            for (int64_t i = 0; i < count; ++i)
                cpu.write_raw_int(c.arg(4) + i,
                                  i < (int64_t)s.size() ? (uint8_t)s[i] : 0, 1);
            h = true; return count;
        }
        h = true; return need;
    };
    S["CharUpperA"] = [](X86& c, bool& h) { h = true; return (int64_t)c.arg(0); };
    S["CharLowerA"] = S["CharUpperA"];
    S["lstrcmpA"] = strcmp_impl;
    S["lstrcmpiA"] = strcmp_impl;
    S["wsprintfA"] = S["sprintf"];
    S["wvsprintfA"] = S["sprintf"];
    // CRT startup / console / locale surface measured with the real
    // Flinch .aex (mirrors pe_runtime.py stubs).
    S["IsProcessorFeaturePresent"] = ret(1);
    S["EncodePointer"] = [](X86& c, bool& h) { h = true; return (int64_t)c.arg(0); };
    S["DecodePointer"] = S["EncodePointer"];
    S["WaitForSingleObjectEx"] = ret(0);
    S["WaitForMultipleObjectsEx"] = ret(0);
    S["TryAcquireSRWLockExclusive"] = ret(1);
    S["TryAcquireSRWLockShared"] = ret(1);
    S["WakeAllConditionVariable"] = ret(0);
    S["WakeConditionVariable"] = ret(0);
    S["SleepConditionVariableSRW"] = ret(1);
    S["SleepConditionVariableCS"] = ret(1);
    S["InitializeSListHead"] = ret(0);
    S["InitializeCriticalSectionAndSpinCount"] = ret(1);
    S["GetExitCodeThread"] = [this](X86& c, bool& h) {
        if (c.arg(1)) cpu.write_raw_int(c.arg(1), 0, 4);
        h = true; return 1;
    };
    S["GetStartupInfoA"] = S["GetStartupInfoW"] = [this](X86& c, bool& h) {
        if (c.arg(0)) {
            std::vector<uint8_t> zeros(104, 0);
            cpu.write(c.arg(0), zeros.data(), 104);
            cpu.write_raw_int(c.arg(0), 104, 4);
        }
        h = true; return 0;
    };
    S["RtlPcToFileHeader"] = [this](X86& c, bool& h) {
        uint64_t pc = c.arg(0);
        bool inside = pc >= load_base && pc < load_base + 0x1000000;
        if (inside && c.arg(1)) cpu.write_raw_int(c.arg(1), load_base, 8);
        h = true; return (int64_t)(inside ? load_base : 0);
    };
    S["ExitThread"] = S["FreeLibraryAndExitThread"] = S["ExitProcess"] =
        S["TerminateProcess"] = [](X86& c, bool&) -> int64_t {
            throw GuestExit((int)c.arg(0));
        };
    S["FindFirstFileW"] = S["FindFirstFileExA"] = S["FindFirstFileExW"] =
        ret(-1);
    S["FindNextFileW"] = ret(0);
    S["GetFileType"] = ret(1);
    S["SetStdHandle"] = ret(1);
    S["FlushFileBuffers"] = ret(1);
    S["GetConsoleOutputCP"] = S["GetConsoleCP"] = ret(65001);
    S["GetConsoleMode"] = ret(0);
    S["GetStdHandle"] = ret(0x1004);
    S["WriteConsoleW"] = S["WriteConsoleA"] = ret(1);
    S["GetACP"] = ret(1252);
    S["GetOEMCP"] = ret(437);
    S["IsValidCodePage"] = ret(1);
    S["GetCPInfo"] = [this](X86& c, bool& h) {
        if (c.arg(1)) {
            std::vector<uint8_t> zeros(20, 0);
            cpu.write(c.arg(1), zeros.data(), 20);
            cpu.write_raw_int(c.arg(1), 1, 4);  // MaxCharSize
            cpu.write_raw_int(c.arg(1) + 4, '?', 1);
        }
        h = true; return 1;
    };
    S["GetEnvironmentStringsW"] = [this](X86&, bool& h) {
        static const char16_t env[] = u"PATH=C:\\ae\0\0";
        uint64_t a = alloc(sizeof(env));
        cpu.write(a, (const uint8_t*)env, sizeof(env));
        h = true; return (int64_t)a;
    };
    S["GetEnvironmentStringsA"] = [this](X86&, bool& h) {
        static const char env[] = "PATH=C:\\ae\0\0";
        uint64_t a = alloc(sizeof(env));
        cpu.write(a, (const uint8_t*)env, sizeof(env));
        h = true; return (int64_t)a;
    };
    S["FreeEnvironmentStringsW"] = S["FreeEnvironmentStringsA"] = ret(1);
    S["GetCommandLineA"] = [this](X86&, bool& h) {
        h = true; return (int64_t)alloc_cstr("ae-host");
    };
    S["GetCommandLineW"] = [this](X86&, bool& h) {
        static const char16_t s[] = u"ae-host";
        uint64_t a = alloc(sizeof(s));
        cpu.write(a, (const uint8_t*)s, sizeof(s));
        h = true; return (int64_t)a;
    };
    S["GetModuleHandleExW"] = S["GetModuleHandleExA"] =
        [this](X86& c, bool& h) {
            if (c.arg(2)) cpu.write_raw_int(c.arg(2), load_base, 8);
            h = true; return 1;
        };
    S["LoadLibraryExW"] = S["LoadLibraryExA"] = S["LoadLibraryA"];
    S["UnhandledExceptionFilter"] = ret(0);
    S["ShellExecuteA"] = S["ShellExecuteW"] = [this](X86& c, bool& h) {
        debug_output.push_back("ShellExecute: " + cstr(c.arg(2)));
        h = true; return 33;
    };
    S["LCMapStringW"] = S["LCMapStringEx"] = [this](X86& c, bool& h) {
        // (locale, flags, src, src_len, dst, dst_len[, ...])
        std::string s = wcstr(c.arg(2));
        int64_t need = (int64_t)s.size() + 1;
        if (c.arg(4) && c.arg(5) >= (uint64_t)need) {
            for (size_t i = 0; i <= s.size(); ++i)
                cpu.write_raw_int(c.arg(4) + 2 * i, (uint8_t)s.c_str()[i], 2);
        }
        h = true; return need;
    };
    S["GetStringTypeW"] = S["GetStringTypeA"] = [this](X86& c, bool& h) {
        // (locale, type, src, len, out u16[len])
        int64_t len = (int64_t)c.arg(3);
        std::string s;
        if (len < 0) {
            s = wcstr(c.arg(2));
            len = (int64_t)s.size() + 1;
        } else {
            for (int64_t i = 0; i < len; ++i) {
                uint16_t ch = (uint16_t)cpu.read_raw_int(c.arg(2) + 2 * i, 2);
                s += ch < 0x80 ? (char)ch : '?';
            }
        }
        if (c.arg(4)) {
            for (int64_t i = 0; i < len; ++i) {
                char ch = i < (int64_t)s.size() ? s[i] : 0;
                uint16_t bits = 0;
                if ((ch >= 'A' && ch <= 'Z')) bits = 0x0001 | 0x0100;
                else if (ch >= 'a' && ch <= 'z') bits = 0x0002 | 0x0100;
                else if (ch >= '0' && ch <= '9') bits = 0x0004;
                else if (ch == ' ' || ch == '\t') bits = 0x0008;
                cpu.write_raw_int(c.arg(4) + 2 * i, bits, 2);
            }
        }
        h = true; return 1;
    };
    if (S.count("GetSystemInfo")) {
        S["GetNativeSystemInfo"] = S["GetSystemInfo"];
    }
    S["GetSystemTimeAsFileTime"] = [this](X86& c, bool& h) {
        if (c.arg(0)) cpu.write_raw_int(c.arg(0), 133500000000000000ull, 8);
        h = true; return 0;
    };
}

// ---- PF host (mirrors native_host.py + pf_abi.py) ----
namespace {
// PF_InData offsets
constexpr int kInUtils = 176, kInEffectRef = 184, kInQuality = 192,
              kInVersion = 196, kInApplId = 204, kInNumParams = 208,
              kInCurrentTime = 224, kInTimeStep = 228, kInTotalTime = 232, kInLocalStep = 236,
              kInTimeScale = 240, kInWidth = 252, kInHeight = 256,
              kInExtent = 260, kInDownX = 284, kInDownY = 292, kInPar = 300,
              kInGlobal = 312, kInSequence = 320, kInFrame = 328,
              kInPicaBasic = 384;
// PF_OutData offsets
constexpr int kOutMyVersion = 0, kOutName = 4, kOutGlobal = 40,
              kOutNumParams = 48, kOutSequence = 56, kOutFrame = 72,
              kOutWidth = 80, kOutHeight = 84, kOutFlags = 96,
              kOutReturnMsg = 100, kOutFlags2 = 400;
// PF_LayerDef offsets
constexpr int kLayerFlags = 16, kLayerData = 24, kLayerRowbytes = 32,
              kLayerWidth = 36, kLayerHeight = 40, kLayerExtent = 44,
              kLayerPar = 88, kLayerOriginX = 104, kLayerOriginY = 108;
// PF_ParamDef head offsets
constexpr int kParamId = 0, kParamUiFlags = 8, kParamType = 12,
              kParamName = 16, kParamFlags = 48;
const std::map<std::string, int>& cmd_map() {
    static const std::map<std::string, int> m = {
        {"ABOUT", 0}, {"GLOBAL_SETUP", 1}, {"GLOBAL_SETDOWN", 3},
        {"PARAMS_SETUP", 4}, {"SEQUENCE_SETUP", 5}, {"SEQUENCE_RESETUP", 6},
        {"SEQUENCE_FLATTEN", 7}, {"SEQUENCE_SETDOWN", 8}, {"DO_DIALOG", 9},
        {"FRAME_SETUP", 10}, {"RENDER", 11}, {"FRAME_SETDOWN", 12},
        {"USER_CHANGED_PARAM", 13}, {"UPDATE_PARAMS_UI", 14}, {"EVENT", 15},
        {"GET_EXTERNAL_DEPENDENCIES", 16}, {"COMPLETELY_GENERAL", 17},
        {"QUERY_DYNAMIC_FLAGS", 18}, {"AUDIO_RENDER", 19},
        {"AUDIO_SETUP", 20}, {"AUDIO_SETDOWN", 21},
        {"ARBITRARY_CALLBACK", 22}, {"SMART_PRE_RENDER", 23},
        {"SMART_RENDER", 24}, {"GET_FLATTENED_SEQUENCE_DATA", 25},
        // GPU selectors verified 2026-12-29 (pf_abi.py PF_CMD):
        // SMART_RENDER_GPU=31, GPU_DEVICE_SETUP=32,
        // GPU_DEVICE_SETDOWN=33 -- not 26/27/28 as earlier
        // revisions modelled.  send() refuses them in the
        // default NONE mode; opt-in OPENCL sends them.
        {"SMART_RENDER_GPU", pf::kCmdSmartRenderGpu},
        {"GPU_DEVICE_SETUP", pf::kCmdGpuDeviceSetup},
        {"GPU_DEVICE_SETDOWN", pf::kCmdGpuDeviceSetdown}};
    return m;
}
}  // namespace

std::string GuestParam::type_name() const {
    static const char* kNames[] = {
        "LAYER", "SLIDER", "FIXED", "ANGLE", "CHECKBOX", "COLOR", "POINT",
        "POPUP", "CUSTOM", "NO_DATA", "FLOAT_SLIDER", "ARBITRARY_DATA",
        "PATH", "GROUP_START", "GROUP_END", "BUTTON", "RESERVED",
        "POINT_3D"};
    if (param_type >= 0 && param_type < 18) return kNames[param_type];
    return "TYPE_" + std::to_string(param_type);
}

NativeAeHost::NativeAeHost(
    PeRuntime& runtime, uint64_t effect_main_addr,
    const std::string& gpu_framework_arg,
    std::shared_ptr<EmulatedOpenCLDevice> gpu_device_arg)
    : rt(runtime), effect_main(effect_main_addr) {
    // GPU mode is opt-in.  Default "NONE" is the documented
    // CPU-fallback contract: no device offered, GPU selectors
    // never sent, GPU suite not served.  "OPENCL" offers an
    // emulated device (not a real GPU): the guest's
    // GPU_DEVICE_SETUP / kernel registration / SMART_RENDER_GPU
    // path really runs, dispatch executes the documented
    // OpenCL-C subset on the host CPU.  Offering CUDA/Metal/
    // DirectX would fake a device whose kernels we cannot
    // intercept, so those frameworks are refused here rather
    // than silently downgraded (mirrors native_host.py).
    if (gpu_framework_arg != "NONE" && gpu_framework_arg != "OPENCL" &&
        gpu_framework_arg != "METAL" && gpu_framework_arg != "CUDA" &&
        gpu_framework_arg != "DIRECTX")
        throw std::invalid_argument("unknown gpu_framework '" +
                                    gpu_framework_arg + "'");
    if (gpu_framework_arg != "NONE" && gpu_framework_arg != "OPENCL")
        throw std::invalid_argument(
            "gpu_framework=" + gpu_framework_arg +
            ": no emulated device for this framework (kernels are "
            "not interceptable here); offer OPENCL or NONE (CPU "
            "fallback)");
    gpu_framework = gpu_framework_arg;
    gpu_device = gpu_device_arg;
    if (gpu_framework == "OPENCL") {
        if (!gpu_device)
            gpu_device = std::make_shared<EmulatedOpenCLDevice>();
        if (!gpu_device->imports_installed) gpu_device->install(rt);
    }
    GuestParam input;
    input.name = "Input";
    input.param_type = 0;
    params.push_back(input);
    in_addr_ = rt.alloc(1024);
    out_addr_ = rt.alloc(1024);
    params_addr_ = rt.alloc(8 * 512);
    output_addr_ = rt.alloc(pf::kLayerDefSize + 64);
    effect_ref_ = rt.alloc(64);
    params[0].addr = rt.alloc(pf::kParamDefSize + 64);
    build_callbacks();
}
uint64_t NativeAeHost::table(const std::vector<X86::HostFn>& entries,
                             const std::string& tag) {
    uint64_t addr = rt.alloc(8 * std::max<size_t>(entries.size(), 1));
    for (size_t i = 0; i < entries.size(); ++i) {
        if (!entries[i]) continue;
        uint64_t tramp = rt.register_host(
            "host_cb_" + tag + "_" + std::to_string(i), entries[i]);
        rt.cpu.write_raw_int(addr + 8 * i, tramp, 8);
    }
    return addr;
}
X86::HostFn NativeAeHost::stub(const std::string& label, int64_t retv) {
    return [this, label, retv](X86&, bool& has) {
        suite_calls.push_back(label);
        has = true;
        return retv;
    };
}
int64_t NativeAeHost::iterate_impl(X86& c, bool& h, int pixel_size,
                                   int arg_shift) {
    auto fields = [this](uint64_t a) {
        return std::array<uint64_t, 4>{
            rt.cpu.read_raw_int(a + kLayerData, 8),
            rt.cpu.read_raw_int(a + kLayerRowbytes, 4),
            rt.cpu.read_raw_int(a + kLayerWidth, 4),
            rt.cpu.read_raw_int(a + kLayerHeight, 4)};
    };
    auto src = fields(c.arg(3));
    auto dst = fields(c.arg(7 + arg_shift));
    int x0 = 0, y0 = 0, x1 = (int)dst[2], y1 = (int)dst[3];
    if (c.arg(4)) {
        x0 = s32(rt.cpu.read_raw_int(c.arg(4), 4));
        y0 = s32(rt.cpu.read_raw_int(c.arg(4) + 4, 4));
        x1 = s32(rt.cpu.read_raw_int(c.arg(4) + 8, 4));
        y1 = s32(rt.cpu.read_raw_int(c.arg(4) + 12, 4));
    }
    int ox = 0, oy = 0;
    if (arg_shift && c.arg(5)) {
        ox = s32(rt.cpu.read_raw_int(c.arg(5), 4));
        oy = s32(rt.cpu.read_raw_int(c.arg(5) + 4, 4));
    }
    uint64_t in_px = rt.alloc(pixel_size), out_px = rt.alloc(pixel_size);
    h = true;
    for (int y = std::max(y0, 0); y < std::min(y1, (int)dst[3]); ++y) {
        int sy = std::min(std::max(y - oy, 0),
                          std::max((int)src[3] - 1, 0));
        for (int x = std::max(x0, 0); x < std::min(x1, (int)dst[2]); ++x) {
            int sx = std::min(std::max(x - ox, 0),
                              std::max((int)src[2] - 1, 0));
            uint64_t s_off = src[0] + sy * src[1] + sx * pixel_size;
            auto px = rt.cpu.read(s_off, pixel_size);
            rt.cpu.write(in_px, px.data(), pixel_size);
            rt.cpu.write(out_px, px.data(), pixel_size);
            uint64_t err = rt.call_guest(
                c.arg(6 + arg_shift),
                {c.arg(5 + arg_shift), (uint64_t)x, (uint64_t)y,
                 in_px, out_px});
            if (err & 0xFFFFFFFFull)
                return (int64_t)(err & 0xFFFFFFFFull);
            auto opx = rt.cpu.read(out_px, pixel_size);
            rt.cpu.write(dst[0] + y * dst[1] + x * pixel_size,
                         opx.data(), pixel_size);
        }
    }
    return (int64_t)0;
}
void NativeAeHost::build_callbacks() {
    std::vector<X86::HostFn> inter(22);
    inter[0] = [this](X86& c, bool& h) {  // checkout_param
        // Animated values not modelled: current value returned
        // whatever time was asked; asks recorded (mirrors Python).
        checkout_times.push_back({s32(c.arg(1)), s32(c.arg(2)),
                                  s32(c.arg(3)), (long long)c.arg(4)});
        int index = s32(c.arg(1));
        uint64_t out_p = c.arg(5);
        h = true;
        if (index < 0 || index >= (int)params.size()) return (int64_t)513;
        write_param_def(out_p, params[index]);
        return (int64_t)0;
    };
    inter[1] = stub("inter.checkin_param");
    inter[2] = [this](X86& c, bool& h) {  // add_param
        int index = s32(c.arg(1));
        uint64_t def_p = c.arg(2);
        h = true;
        if (!collecting_) return (int64_t)516;
        GuestParam p = parse_param_def(def_p);
        if (index == -1 || index == (int)params.size()) params.push_back(p);
        else if (index > 0 && index < (int)params.size())
            params.insert(params.begin() + index, p);
        else return (int64_t)513;
        params.back().addr = rt.alloc(pf::kParamDefSize + 64);
        // inserted param may not be back(); fix its addr:
        for (auto& q : params)
            if (!q.addr) q.addr = rt.alloc(pf::kParamDefSize + 64);
        return (int64_t)0;
    };
    inter[3] = stub("inter.abort");
    inter[4] = stub("inter.progress");
    inter[5] = [this](X86& c, bool& h) {  // register_ui
        uint64_t ci = c.arg(1);
        h = true;
        if (!ci) return (int64_t)516;
        CustomUiRecord r;
        auto rd = [&](int off) {
            return s32(rt.cpu.read_raw_int(ci + off, 4));
        };
        r.events = rd(4);
        r.comp_ui_width = rd(8); r.comp_ui_height = rd(12);
        r.comp_ui_alignment = rd(16);
        r.layer_ui_width = rd(20); r.layer_ui_height = rd(24);
        r.layer_ui_alignment = rd(28);
        r.preview_ui_width = rd(32); r.preview_ui_height = rd(36);
        r.preview_ui_alignment = rd(40);
        custom_ui = r;
        suite_calls.push_back("inter.register_ui");
        return (int64_t)0;
    };
    inter[6] = stub("inter.checkout_layer_audio", 516);
    inter[7] = stub("inter.checkin_layer_audio");
    inter[8] = stub("inter.get_audio_data", 516);
    inter_addr_ = table(inter, "inter");
    std::vector<X86::HostFn> utils;
    for (int i = 0; i < 96; ++i)
        utils.push_back([this, i](X86&, bool& h) {
            utils_calls.push_back(i);
            h = true;
            return (int64_t)0;
        });
    // PF_UtilCallbacks field order: ... iterate=11,
    // iterate_origin=16, embedded PF_ANSICallbacks at 26
    // (atan..tan, sprintf=41, strcpy=42, asin=43, acos=44).
    // A real guest (MSX1PaletteQuantizer) writes its ABOUT text
    // through ansi.sprintf; with a stub it stayed empty.
    utils[11] = [this](X86& c, bool& h) {
        utils_calls.push_back(11);
        return iterate_impl(c, h, 4, 0);
    };
    utils[16] = [this](X86& c, bool& h) {
        utils_calls.push_back(16);
        return iterate_impl(c, h, 4, 1);
    };
    {
        using D1 = double (*)(double);
        using D2 = double (*)(double, double);
        auto m1 = [this](int idx, D1 fn) {
            return [this, idx, fn](X86& c, bool& h) {
                utils_calls.push_back(idx);
                c.set_return_f64(fn(c.arg_f64(0)));
                h = false;
                return (int64_t)0;
            };
        };
        auto m2 = [this](int idx, D2 fn) {
            return [this, idx, fn](X86& c, bool& h) {
                utils_calls.push_back(idx);
                c.set_return_f64(fn(c.arg_f64(0), c.arg_f64(1)));
                h = false;
                return (int64_t)0;
            };
        };
        utils[26] = m1(26, std::atan);
        utils[27] = m2(27, std::atan2);
        utils[28] = m1(28, std::ceil);
        utils[29] = m1(29, std::cos);
        utils[30] = m1(30, std::exp);
        utils[31] = m1(31, std::fabs);
        utils[32] = m1(32, std::floor);
        utils[33] = m2(33, std::fmod);
        utils[34] = m2(34, std::hypot);
        utils[35] = m1(35, std::log);
        utils[36] = m1(36, std::log10);
        utils[37] = m2(37, std::pow);
        utils[38] = m1(38, std::sin);
        utils[39] = m1(39, std::sqrt);
        utils[40] = m1(40, std::tan);
        utils[43] = m1(43, std::asin);
        utils[44] = m1(44, std::acos);
    }
    utils[41] = [this](X86& c, bool& h) {  // ansi.sprintf
        utils_calls.push_back(41);
        std::string s = rt.format_guest(rt.cstr(c.arg(1)), c, 2);
        rt.cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true;
        return (int64_t)s.size();
    };
    utils[42] = [this](X86& c, bool& h) {  // ansi.strcpy
        utils_calls.push_back(42);
        std::string s = rt.cstr(c.arg(1), 4096);
        rt.cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
        h = true;
        return (int64_t)c.arg(0);
    };
    utils_addr_ = table(utils, "utils");
    std::vector<X86::HostFn> basic(7);
    basic[0] = [this](X86& c, bool& h) {  // AcquireSuite
        std::string name = rt.cstr(c.arg(0));
        int version = s32(c.arg(1));
        uint64_t out_pp = c.arg(2);
        h = true;
        auto it = suites_.find({name, version});
        if (it == suites_.end())
            for (auto& kv : suites_)
                if (kv.first.first == name) { it = suites_.find(kv.first); break; }
        if (name == pf::kGpuDeviceSuiteName)
            gpu_suite_requests.push_back(name + " v" +
                                         std::to_string(version));
        if (it == suites_.end()) {
            // In NONE mode the GPU suite is deliberately not
            // served: handing the guest CPU pointers as if they
            // were CUDA/OpenCL/Metal device memory would be a
            // fake; it must fall back to CPU.  With an emulated
            // OPENCL device offered the suite is registered in
            // register_suites().
            missing_suites.push_back(name + " v" + std::to_string(version));
            rt.cpu.write_raw_int(out_pp, 0, 8);
            return (int64_t)1;
        }
        rt.cpu.write_raw_int(out_pp, it->second, 8);
        return (int64_t)0;
    };
    basic[1] = stub("SPBasic.ReleaseSuite");
    basic[2] = [this](X86& c, bool& h) {
        h = true;
        return (int64_t)(rt.cstr(c.arg(0)) == rt.cstr(c.arg(1)) ? 1 : 0);
    };
    basic[3] = [this](X86& c, bool& h) {
        uint64_t addr = rt.alloc(std::max<uint64_t>(c.arg(0), 1));
        rt.cpu.write_raw_int(c.arg(1), addr, 8);
        h = true; return (int64_t)0;
    };
    basic[4] = [this](X86& c, bool& h) { rt.free_mem(c.arg(0)); h = true; return (int64_t)0; };
    basic[5] = [this](X86& c, bool& h) {
        uint64_t old = c.arg(0), size = c.arg(1);
        uint64_t addr = rt.alloc(std::max<uint64_t>(size, 1));
        if (old) {
            auto bytes = rt.cpu.read(old, std::min<uint64_t>(size, 1 << 20));
            rt.cpu.write(addr, bytes.data(), bytes.size());
            rt.free_mem(old);
        }
        rt.cpu.write_raw_int(c.arg(2), addr, 8);
        h = true; return (int64_t)0;
    };
    basic[6] = stub("SPBasic.Undefined", 1);
    basic_suite_addr_ = table(basic, "basic");
    register_suites();
}
void NativeAeHost::register_suites() {
    auto reg = [this](std::vector<std::pair<std::string, int>> nv,
                      std::vector<X86::HostFn> entries) {
        uint64_t t = table(entries, nv[0].first);
        for (auto& p : nv) suites_[p] = t;
    };
    auto stubs = [this](const std::string& label, int n) {
        std::vector<X86::HostFn> v;
        for (int i = 0; i < n; ++i) v.push_back(stub(label + "[" + std::to_string(i) + "]"));
        return v;
    };
    // Handle suite
    reg({{"PF Handle Suite", 1}},
        {[this](X86& c, bool& h) {
             uint64_t data = rt.alloc(std::max<uint64_t>(c.arg(0), 1));
             uint64_t handle = rt.alloc(8);
             rt.cpu.write_raw_int(handle, data, 8);
             handles_[handle] = {data, c.arg(0)};
             h = true; return (int64_t)handle;
         },
         [this](X86& c, bool& h) {
             h = true;
             auto it = handles_.find(c.arg(0));
             return (int64_t)(it == handles_.end() ? 0 : it->second.first);
         },
         stub("Handle.unlock"),
         [this](X86& c, bool& h) {
             auto it = handles_.find(c.arg(0));
             if (it != handles_.end()) {
                 rt.free_mem(it->second.first);
                 rt.free_mem(c.arg(0));
                 handles_.erase(it);
             }
             h = true; return (int64_t)0;
         },
         [this](X86& c, bool& h) {
             h = true;
             auto it = handles_.find(c.arg(0));
             return (int64_t)(it == handles_.end() ? 0 : it->second.second);
         },
         [this](X86& c, bool& h) {
             auto it = handles_.find(c.arg(0));
             h = true;
             if (it == handles_.end()) return (int64_t)4;
             uint64_t data = rt.alloc(std::max<uint64_t>(c.arg(1), 1));
             auto bytes = rt.cpu.read(it->second.first,
                                      std::min(c.arg(1), it->second.second));
             rt.cpu.write(data, bytes.data(), bytes.size());
             rt.free_mem(it->second.first);
             it->second = {data, c.arg(1)};
             rt.cpu.write_raw_int(c.arg(0), data, 8);
             return (int64_t)0;
         }});
    reg({{"PF Param Utils Suite", 1}, {"PF Param Utils Suite", 3}},
        stubs("ParamUtils", 8));
    auto iterate = [this](int pixel_size) {
        return [this, pixel_size](X86& c, bool& h) {
            return iterate_impl(c, h, pixel_size, 0);
        };
    };
    {
        // Suite names are case-sensitive and inconsistent in
        // the SDK: "PF Iterate8 Suite" but "PF iterate16
        // Suite" / "PF iterateFloat Suite".  Invented names
        // kept as aliases for our own samples.  (A real guest,
        // MSX1PaletteQuantizer, acquires PF_Iterate8Suite2.)
        auto v = stubs("Iterate", 6);
        v[0] = iterate(4);
        reg({{"PF Iterate8 Suite", 1}, {"PF Iterate8 Suite", 2},
             {"PF Iterate Suite", 1}, {"PF Iterate Suite", 2}}, v);
        auto vf = stubs("IterateFloat", 4);
        vf[0] = iterate(16);
        reg({{"PF iterateFloat Suite", 1},
             {"PF iterateFloat Suite", 2},
             {"PF Iterate Float Suite", 1}}, vf);
        auto v16 = stubs("Iterate16", 4);
        v16[0] = iterate(8);
        reg({{"PF iterate16 Suite", 1}, {"PF iterate16 Suite", 2},
             {"PF Iterate 16 Suite", 1},
             {"PF Iterate 16 Suite", 2}}, v16);
    }
    auto dispose_world = [this](X86& c, bool& h) {
        uint64_t data = rt.cpu.read_raw_int(c.arg(1) + kLayerData, 8);
        if (data) rt.free_mem(data);
        h = true; return (int64_t)0;
    };
    // AEGP Memory Suite: new/free/lock/unlock/size/resize handle
    // (mirrors native_host.py; measured need: guests that acquire
    // AEGP suites during ABOUT/setup throw if AcquireSuite fails).
    reg({{"AEGP Memory Suite", 1}},
        {[this](X86& c, bool& h) {  // (plugin_id,name,size,flags,handleP)
             uint64_t size = c.arg(2);
             uint64_t data = rt.alloc(std::max<uint64_t>(size, 1));
             uint64_t handle = rt.alloc(8);
             rt.cpu.write_raw_int(handle, data, 8);
             handles_[handle] = {data, size};
             if (c.arg(4)) rt.cpu.write_raw_int(c.arg(4), handle, 8);
             h = true; return (int64_t)0;
         },
         [this](X86& c, bool& h) {  // free handle
             auto it = handles_.find(c.arg(0));
             if (it != handles_.end()) {
                 rt.free_mem(it->second.first);
                 rt.free_mem(c.arg(0));
                 handles_.erase(it);
             }
             h = true; return (int64_t)0;
         },
         [this](X86& c, bool& h) {  // (handle, ptrP)
             auto it = handles_.find(c.arg(0));
             uint64_t data = it == handles_.end() ? 0 : it->second.first;
             if (c.arg(1)) rt.cpu.write_raw_int(c.arg(1), data, 8);
             h = true; return (int64_t)(data ? 0 : 1);
         },
         stub("AEGPMemory.unlock"),
         [this](X86& c, bool& h) {  // (handle, sizeP)
             auto it = handles_.find(c.arg(0));
             if (c.arg(1))
                 rt.cpu.write_raw_int(c.arg(1),
                     it == handles_.end() ? 0 : it->second.second, 8);
             h = true; return (int64_t)0;
         },
         [this](X86& c, bool& h) {  // (name, new_size, handleP)
             uint64_t size = c.arg(1);
             uint64_t handle = c.arg(2)
                 ? rt.cpu.read_raw_int(c.arg(2), 8) : 0;
             auto it = handles_.find(handle);
             h = true;
             if (it == handles_.end()) return (int64_t)1;
             uint64_t data = rt.alloc(std::max<uint64_t>(size, 1));
             auto bytes = rt.cpu.read(it->second.first,
                                      std::min(size, it->second.second));
             rt.cpu.write(data, bytes.data(), bytes.size());
             rt.free_mem(it->second.first);
             it->second = {data, size};
             rt.cpu.write_raw_int(handle, data, 8);
             return (int64_t)0;
         },
         stub("AEGPMemory[6]"), stub("AEGPMemory[7]")});
    // AEGP Utility Suite: entry 0 = ReportInfo(plugin_id, info).
    // Measured with the real Flinch .aex: ABOUT acquires
    // "AEGP Utility Suite" v13 (name fallback serves this table)
    // and throws a C++ exception if AcquireSuite fails.
    reg({{"AEGP Utility Suite", 1}, {"AEGP Utility Suite", 5}},
        {[this](X86& c, bool& h) {
             rt.debug_output.push_back(rt.cstr(c.arg(1)));
             h = true; return (int64_t)0;
         },
         stub("AEGPUtility[1]"), stub("AEGPUtility[2]"),
         stub("AEGPUtility[3]"), stub("AEGPUtility[4]"),
         stub("AEGPUtility[5]"), stub("AEGPUtility[6]"),
         stub("AEGPUtility[7]")});
    // PF_WorldSuite1: new_world(effect_ref,w,h,flags,worldP),
    // dispose_world.  PF_WorldSuite2: PF_NewWorld(effect_ref,w,h,
    // clear,pixel_format,worldP), PF_DisposeWorld, PF_GetPixelFormat
    // (FOURCC 'argb'/'ae16'/'ae32' little-endian).  Measured with
    // the real Flinch .aex, which acquires v2 and checks the format.
    reg({{"PF World Suite", 1}},
        {[this](X86& c, bool& h) {  // new_world
             int w = s32(c.arg(1)), ht = s32(c.arg(2));
             int rb = w * 16;
             uint64_t data = rt.alloc(std::max(1, rb * ht));
             write_layer_def(c.arg(4), data, w, ht, rb, 3);
             h = true; return (int64_t)0;
         },
         dispose_world});
    reg({{"PF World Suite", 2}},
        {[this](X86& c, bool& h) {  // PF_NewWorld
             int w = s32(c.arg(1)), ht = s32(c.arg(2));
             uint32_t fmt = (uint32_t)c.arg(4);
             int px = fmt == 0x62677261 ? 4 : fmt == 0x36316561 ? 8 : 16;
             int rb = w * px;
             uint64_t data = rt.alloc(std::max(1, rb * ht));
             write_layer_def(c.arg(5), data, w, ht, rb,
                             (px > 4 ? 1 : 0) | 2);
             h = true; return (int64_t)0;
         },
         dispose_world,
         [this](X86& c, bool& h) {  // PF_GetPixelFormat
             int rb = s32(rt.cpu.read_raw_int(c.arg(0) + kLayerRowbytes, 4));
             int w = std::max(1, s32(rt.cpu.read_raw_int(
                                     c.arg(0) + kLayerWidth, 4)));
             int px = rb / w;
             uint32_t fmt = px == 4 ? 0x62677261
                            : px == 8 ? 0x36316561 : 0x32336561;
             if (c.arg(1)) rt.cpu.write_raw_int(c.arg(1), fmt, 4);
             h = true; return (int64_t)0;
         }});
    auto pixel_data = [this](X86& c, bool& h) {
        rt.cpu.write_raw_int(c.arg(1),
                             rt.cpu.read_raw_int(c.arg(0) + kLayerData, 8), 8);
        h = true; return (int64_t)0;
    };
    reg({{"PF Pixel Data Suite", 1}, {"PF Pixel Data Suite", 2}},
        {pixel_data, pixel_data, pixel_data});
    reg({{"AEGP ANSICallbacks Suite", 1}},
        {[this](X86& c, bool& h) {
             std::string s = rt.format_guest(rt.cstr(c.arg(1)), c, 2);
             rt.cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
             h = true; return (int64_t)s.size();
         },
         [this](X86& c, bool& h) {
             std::string s = rt.cstr(c.arg(1), 4096);
             rt.cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
             h = true; return (int64_t)c.arg(0);
         },
         [this](X86& c, bool& h) {
             std::string s = rt.cstr(c.arg(1), 4096).substr(0, c.arg(2));
             std::vector<uint8_t> b(c.arg(2), 0);
             std::memcpy(b.data(), s.data(), s.size());
             rt.cpu.write(c.arg(0), b.data(), b.size());
             h = true; return (int64_t)c.arg(0);
         },
         [this](X86& c, bool& h) {
             std::string a = rt.cstr(c.arg(0), 4096), b = rt.cstr(c.arg(1), 4096);
             h = true; return (int64_t)((a > b) - (a < b));
         },
         [this](X86& c, bool& h) {
             std::string s = rt.cstr(c.arg(0), 4096) + rt.cstr(c.arg(1), 4096);
             rt.cpu.write(c.arg(0), (const uint8_t*)s.c_str(), s.size() + 1);
             h = true; return (int64_t)c.arg(0);
         },
         stub("ANSI[5]"), stub("ANSI[6]")});
    for (const char* name : {"PF Helper Suite", "PF Effect UI Suite",
                             "PF Path Data Suite",
                             "PF Path Query Suite", "PF Color Param Suite"})
        reg({{name, 1}, {name, 2}}, stubs(name, 12));
    // PF_PixelFormatSuite1 (Premiere), pf_abi field order.
    // Registration recorded verbatim; premiere_render hands BGRA
    // worlds only for a registered format, else ARGB conversion.
    {
        auto bitdepth_of = [](uint32_t fmt) {
            return fmt == pf::kPixelFormatBgra16 ? 16
                   : fmt == pf::kPixelFormatBgra32 ? 32 : 8;
        };
        auto black_white = [this, bitdepth_of](bool white) {
            return [this, bitdepth_of, white](X86& c, bool& h) {
                uint32_t fmt = (uint32_t)c.arg(0);
                int bd = bitdepth_of(fmt);
                bool bgra = fmt != pf::kPixelFormatArgb8;
                suite_calls.push_back(white ? "PixelFormat.GetWhite"
                                            : "PixelFormat.GetBlack");
                h = true;
                if (!c.arg(1)) return (int64_t)0;
                if (bd == 8) {
                    uint8_t v = white ? 255 : 0;
                    uint8_t raw[4] = {v, v, v, 255};
                    if (!bgra) { raw[0] = 255; raw[3] = v; }
                    rt.cpu.write(c.arg(1), raw, 4);
                } else if (bd == 16) {
                    uint16_t v = white ? pf::kMaxChan16 : 0;
                    uint16_t raw[4] = {v, v, v, pf::kMaxChan16};
                    if (!bgra) { raw[0] = pf::kMaxChan16; raw[3] = v; }
                    rt.cpu.write(c.arg(1), (const uint8_t*)raw, 8);
                } else {
                    float v = white ? 1.0f : 0.0f;
                    float raw[4] = {v, v, v, 1.0f};
                    if (!bgra) { raw[0] = 1.0f; raw[3] = v; }
                    rt.cpu.write(c.arg(1), (const uint8_t*)raw, 16);
                }
                return (int64_t)0;
            };
        };
        reg({{"PF Pixel Format Suite", 1}},
            {[this](X86& c, bool& h) {  // AddSupportedPixelFormat
                 uint32_t fmt = (uint32_t)c.arg(1);
                 if (std::find(premiere_pixel_formats.begin(),
                               premiere_pixel_formats.end(), fmt) ==
                     premiere_pixel_formats.end())
                     premiere_pixel_formats.push_back(fmt);
                 suite_calls.push_back(
                     "PixelFormat.AddSupportedPixelFormat");
                 h = true; return (int64_t)0;
             },
             [this](X86&, bool& h) {  // ClearSupportedPixelFormats
                 premiere_pixel_formats.clear();
                 h = true; return (int64_t)0;
             },
             [this, bitdepth_of](X86& c, bool& h) {  // NewWorldOf...
                 uint32_t fmt = (uint32_t)c.arg(1);
                 int w = s32(c.arg(2)), ht = s32(c.arg(3));
                 int bd = bitdepth_of(fmt);
                 int px = bd == 8 ? 4 : bd == 16 ? 8 : 16;
                 int rb = w * px;
                 uint64_t data = rt.alloc(std::max(1, rb * ht));
                 uint64_t world = rt.alloc(pf::kLayerDefSize + 64);
                 write_layer_def(world, data, w, ht, rb,
                                 bd > 8 ? 1 : 0);
                 suite_world_formats_[world] = fmt;
                 rt.cpu.write_raw_int(c.arg(4), world, 8);
                 h = true; return (int64_t)0;
             },
             dispose_world,
             [this](X86& c, bool& h) {  // GetPixelFormat
                 uint32_t fmt = pf::kPixelFormatArgb8;
                 auto it = suite_world_formats_.find(c.arg(0));
                 if (it != suite_world_formats_.end()) fmt = it->second;
                 else if (last_premiere_path == "bgra-direct") {
                     int rb = s32(rt.cpu.read_raw_int(
                         c.arg(0) + kLayerRowbytes, 4));
                     int w = std::max(1, s32(rt.cpu.read_raw_int(
                         c.arg(0) + kLayerWidth, 4)));
                     int px = std::abs(rb) / w;
                     fmt = px == 8 ? pf::kPixelFormatBgra16
                           : px == 16 ? pf::kPixelFormatBgra32
                                      : pf::kPixelFormatBgra8;
                 }
                 if (c.arg(1)) rt.cpu.write_raw_int(c.arg(1), fmt, 4);
                 h = true; return (int64_t)0;
             },
             black_white(false), black_white(true),
             [this, bitdepth_of](X86& c, bool& h) {  // ConvertColor...
                 uint32_t fmt = (uint32_t)c.arg(1);
                 int bd = bitdepth_of(fmt);
                 bool bgra = fmt != pf::kPixelFormatArgb8;
                 float argb[4];
                 auto raw = rt.cpu.read(c.arg(2), 16);
                 std::memcpy(argb, raw.data(), 16);
                 float chans[4] = {argb[0], argb[1], argb[2], argb[3]};
                 if (bgra) {
                     chans[0] = argb[3]; chans[1] = argb[2];
                     chans[2] = argb[1]; chans[3] = argb[0];
                 }
                 h = true;
                 if (bd == 8) {
                     uint8_t out[4];
                     for (int i = 0; i < 4; i++)
                         out[i] = (uint8_t)std::clamp(
                             std::lround(chans[i] * 255.0f), 0L, 255L);
                     rt.cpu.write(c.arg(3), out, 4);
                 } else if (bd == 16) {
                     uint16_t out[4];
                     for (int i = 0; i < 4; i++)
                         out[i] = (uint16_t)std::clamp(
                             std::lround(chans[i] * pf::kMaxChan16),
                             0L, (long)pf::kMaxChan16);
                     rt.cpu.write(c.arg(3), (const uint8_t*)out, 8);
                 } else {
                     rt.cpu.write(c.arg(3), (const uint8_t*)chans, 16);
                 }
                 return (int64_t)0;
             }});
    }
    // PF_EffectCustomUISuite entry 0 = PF_GetDrawingReference;
    // modelled Drawbot suite records PaintRect (pf_abi.py).
    {
        auto v = stubs("CustomUI", 12);
        v[0] = [this](X86& c, bool& h) {
            uint64_t ref = rt.alloc(64);
            draw_refs_[ref] = c.arg(0);
            if (c.arg(1)) rt.cpu.write_raw_int(c.arg(1), ref, 8);
            suite_calls.push_back("CustomUI.GetDrawingReference");
            h = true; return (int64_t)0;
        };
        reg({{"PF Effect Custom UI Suite", 1},
             {"PF Effect Custom UI Suite", 2}}, v);
        reg({{"PF Drawbot Suite", 1}},
            {[this](X86& c, bool& h) {  // GetSurface
                 h = true;
                 if (!draw_refs_.count(c.arg(0))) return (int64_t)516;
                 uint64_t surface = rt.alloc(64);
                 surfaces_[surface] = c.arg(0);
                 if (c.arg(1))
                     rt.cpu.write_raw_int(c.arg(1), surface, 8);
                 return (int64_t)0;
             },
             [this](X86& c, bool& h) {  // PaintRect
                 h = true;
                 if (!surfaces_.count(c.arg(0))) return (int64_t)516;
                 SwatchRecord sw;
                 for (int i = 0; i < 4; i++)
                     sw.rect[i] = s32(rt.cpu.read_raw_int(
                         c.arg(1) + 4 * i, 4));
                 auto raw = rt.cpu.read(c.arg(2), 16);
                 std::memcpy(sw.color, raw.data(), 16);
                 swatches.push_back(sw);
                 suite_calls.push_back("Drawbot.PaintRect");
                 return (int64_t)0;
             }});
    }
    if (gpu_framework != "NONE") {
        // PF GPU Device Suite v1, 15 entries in public-binding
        // order (pf_abi.PF_GPU_DEVICE_SUITE_FIELDS).  Only served
        // when an emulated device is offered; in NONE mode
        // AcquireSuite fails and is recorded, as before.
        auto bind = [this](int64_t (NativeAeHost::*fn)(X86&, bool&)) {
            return [this, fn](X86& c, bool& h) {
                return (this->*fn)(c, h);
            };
        };
        reg({{pf::kGpuDeviceSuiteName, pf::kGpuDeviceSuiteVersion}},
            {bind(&NativeAeHost::gpu_get_device_count),
             bind(&NativeAeHost::gpu_get_device_info),
             bind(&NativeAeHost::gpu_exclusive_access),
             bind(&NativeAeHost::gpu_exclusive_access),
             bind(&NativeAeHost::gpu_alloc_device_memory),
             bind(&NativeAeHost::gpu_free_device_memory),
             bind(&NativeAeHost::gpu_purge_memory),
             bind(&NativeAeHost::gpu_alloc_host_memory),
             bind(&NativeAeHost::gpu_free_host_memory),
             bind(&NativeAeHost::gpu_purge_memory),
             bind(&NativeAeHost::gpu_create_world),
             bind(&NativeAeHost::gpu_dispose_world),
             bind(&NativeAeHost::gpu_world_data),
             bind(&NativeAeHost::gpu_world_size),
             bind(&NativeAeHost::gpu_world_device_index)});
    }
}
// GPU device suite handlers (only when an emulated device is
// offered; mirror native_host.py _gpu_*).  PF_Err codes: 0 none,
// 4 out of memory, 516 bad callback param.
int64_t NativeAeHost::gpu_get_device_count(X86& c, bool& h) {
    if (c.arg(1)) rt.cpu.write_raw_int(c.arg(1), 1, 4);
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_get_device_info(X86& c, bool& h) {
    uint64_t info_p = c.arg(2);
    h = true;
    if (!info_p) return 516;
    std::vector<uint8_t> zeros(pf::kGpuDeviceInfoSize, 0);
    rt.cpu.write_raw(info_p, zeros.data(), zeros.size());
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoFramework,
                         (uint32_t)pf::kGpuFrameworkOpenCl, 4);
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoCompatible, 1, 1);
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoPlatform,
                         gpu_device->platform, 8);
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoDevice, gpu_device->device,
                         8);
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoContext,
                         gpu_device->context, 8);
    rt.cpu.write_raw_int(info_p + pf::kGpuInfoQueue, gpu_device->queue,
                         8);
    return 0;
}
int64_t NativeAeHost::gpu_exclusive_access(X86&, bool& h) {
    // Full GPU plugins already hold exclusive access during
    // SMART_RENDER_GPU; explicit acquire/release is a no-op on
    // the single emulated device, recorded for measurement.
    suite_calls.push_back("GPUDevice.exclusive_access");
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_alloc_device_memory(X86& c, bool& h) {
    uint64_t size = c.arg(2), out_pp = c.arg(3);
    auto [tok, code] = gpu_device->create_buffer(size);
    if (out_pp) rt.cpu.write_raw_int(out_pp, tok, 8);
    h = true;
    return code == 0 ? 0 : 4;
}
int64_t NativeAeHost::gpu_free_device_memory(X86& c, bool& h) {
    gpu_device->release(c.arg(2));
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_purge_memory(X86& c, bool& h) {
    // Nothing is cached host-side to purge; report 0 honestly.
    if (c.arg(3)) rt.cpu.write_raw_int(c.arg(3), 0, 8);
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_alloc_host_memory(X86& c, bool& h) {
    // Pinned host memory is guest-addressable CPU memory here.
    uint64_t size = c.arg(2), out_pp = c.arg(3);
    uint64_t addr = rt.alloc(std::max<uint64_t>(size, 1));
    if (out_pp) rt.cpu.write_raw_int(out_pp, addr, 8);
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_free_host_memory(X86& c, bool& h) {
    rt.free_mem(c.arg(2));
    h = true;
    return 0;
}
int64_t NativeAeHost::gpu_create_world(X86& c, bool& h) {
    // (effect_ref, device_index, width, height, par, field,
    //  pixel_format, clear, worldPP)
    int width = s32(c.arg(2)), height = s32(c.arg(3));
    uint32_t pixel_format = (uint32_t)c.arg(6);
    uint64_t world_pp = c.arg(8);
    gpu_world_pixel_formats.push_back(pixel_format);
    h = true;
    if (width <= 0 || height <= 0 || !world_pp) return 516;
    int rowbytes = width * 16;
    auto [tok, code] =
        gpu_device->create_buffer((uint64_t)rowbytes * height);
    if (code != 0) return 4;
    uint64_t world = rt.alloc(pf::kLayerDefSize + 64);
    // GPU world: data=NULL, metadata valid, BGRA128 lanes.
    write_layer_def(world, 0, width, height, rowbytes, 3);
    gpu_worlds[world] = {tok, width, height, rowbytes, true};
    rt.cpu.write_raw_int(world_pp, world, 8);
    return 0;
}
int64_t NativeAeHost::gpu_dispose_world(X86& c, bool& h) {
    uint64_t world = c.arg(1);
    auto it = gpu_worlds.find(world);
    h = true;
    if (it == gpu_worlds.end() || !it->second.owned)
        // Guests may only dispose worlds they created.
        return 516;
    gpu_device->release(it->second.mem);
    gpu_worlds.erase(it);
    return 0;
}
int64_t NativeAeHost::gpu_world_data(X86& c, bool& h) {
    auto it = gpu_worlds.find(c.arg(1));
    h = true;
    if (it == gpu_worlds.end() || !c.arg(2)) return 516;
    rt.cpu.write_raw_int(c.arg(2), it->second.mem, 8);
    return 0;
}
int64_t NativeAeHost::gpu_world_size(X86& c, bool& h) {
    auto it = gpu_worlds.find(c.arg(1));
    h = true;
    if (it == gpu_worlds.end() || !c.arg(2)) return 516;
    rt.cpu.write_raw_int(
        c.arg(2), (uint64_t)it->second.rowbytes * it->second.height, 8);
    return 0;
}
int64_t NativeAeHost::gpu_world_device_index(X86& c, bool& h) {
    h = true;
    if (!gpu_worlds.count(c.arg(1)) || !c.arg(2)) return 516;
    rt.cpu.write_raw_int(c.arg(2), 0, 4);
    return 0;
}
GuestParam NativeAeHost::parse_param_def(uint64_t addr) {
    GuestParam p;
    auto raw = rt.cpu.read(addr + kParamName, 32);
    p.name = std::string((const char*)raw.data(),
                         strnlen((const char*)raw.data(), 32));
    p.param_type = s32(rt.cpu.read_raw_int(addr + kParamType, 4));
    p.param_id = s32(rt.cpu.read_raw_int(addr + kParamId, 4));
    p.flags = s32(rt.cpu.read_raw_int(addr + kParamFlags, 4));
    p.ui_flags = s32(rt.cpu.read_raw_int(addr + kParamUiFlags, 4));
    uint64_t u = addr + pf::kParamUOffset;
    std::string t = p.type_name();
    if (t == "FLOAT_SLIDER") {
        p.value = f64bits(rt.cpu.read_raw_int(u + 0, 8));
        p.dephault = f32bits((uint32_t)rt.cpu.read_raw_int(u + 64, 4));
        p.valid_min = f32bits((uint32_t)rt.cpu.read_raw_int(u + 48, 4));
        p.valid_max = f32bits((uint32_t)rt.cpu.read_raw_int(u + 52, 4));
        p.slider_min = f32bits((uint32_t)rt.cpu.read_raw_int(u + 56, 4));
        p.slider_max = f32bits((uint32_t)rt.cpu.read_raw_int(u + 60, 4));
        p.has_value = true;
    } else if (t == "SLIDER" || t == "FIXED") {
        // PF_SliderDef/PF_FixedSliderDef: value, phase, value_desc[32],
        // valid_min/max, slider_min/max, dephault (patch 0042 fixes
        // the dephault offset 64 -> 56 and reads the ranges).
        // FIXED values are PF_Fixed 16.16; expose real numbers.
        const double unit = t == "FIXED" ? 65536.0 : 1.0;
        p.value = s32(rt.cpu.read_raw_int(u + 0, 4)) / unit;
        p.valid_min = s32(rt.cpu.read_raw_int(u + 40, 4)) / unit;
        p.valid_max = s32(rt.cpu.read_raw_int(u + 44, 4)) / unit;
        p.slider_min = s32(rt.cpu.read_raw_int(u + 48, 4)) / unit;
        p.slider_max = s32(rt.cpu.read_raw_int(u + 52, 4)) / unit;
        p.dephault = s32(rt.cpu.read_raw_int(u + 56, 4)) / unit;
        p.has_value = true;
    } else if (t == "CHECKBOX") {
        p.value = rt.cpu.read_raw_int(u + 0, 1) ? 1 : 0;
        p.dephault = rt.cpu.read_raw_int(u + 1, 1) ? 1 : 0;
        p.has_value = true;
    } else if (t == "POPUP") {
        p.value = s32(rt.cpu.read_raw_int(u + 0, 4));
        p.dephault = (int16_t)rt.cpu.read_raw_int(u + 6, 2);
        uint64_t names_p = rt.cpu.read_raw_int(u + 8, 8);
        p.num_choices = (int16_t)rt.cpu.read_raw_int(u + 4, 2);
        if (names_p) p.names = rt.cstr(names_p, 512);
        p.has_value = true;
    } else if (t == "ANGLE") {
        p.value = s32(rt.cpu.read_raw_int(u + 0, 4)) / 65536.0;
        p.dephault = s32(rt.cpu.read_raw_int(u + 4, 4)) / 65536.0;
        p.valid_min = s32(rt.cpu.read_raw_int(u + 8, 4)) / 65536.0;
        p.valid_max = s32(rt.cpu.read_raw_int(u + 12, 4)) / 65536.0;
        p.has_value = true;
    } else if (t == "COLOR") {
        // PF_ColorDef: PF_Pixel value, PF_Pixel dephault (a,r,g,b u8).
        auto px = [&](int off, double* out) {
            for (int i = 0; i < 4; i++)
                out[i] = rt.cpu.read_raw_int(u + off + i, 1);
        };
        double v[4], d[4];
        px(0, v);
        px(4, d);
        p.value = v[0]; p.value2 = v[1]; p.value3 = v[2]; p.value4 = v[3];
        p.dephault = d[0]; p.dephault2 = d[1];
        p.dephault3 = d[2]; p.dephault4 = d[3];
        p.has_value = true;
    } else if (t == "POINT") {
        // PF_PointDef: PF_Fixed value_x/y, dephault_x/y (16.16).
        p.value = s32(rt.cpu.read_raw_int(u + 0, 4)) / 65536.0;
        p.value2 = s32(rt.cpu.read_raw_int(u + 4, 4)) / 65536.0;
        p.dephault = s32(rt.cpu.read_raw_int(u + 8, 4)) / 65536.0;
        p.dephault2 = s32(rt.cpu.read_raw_int(u + 12, 4)) / 65536.0;
        p.has_value = true;
    } else if (t == "BUTTON") {
        uint64_t label_p = rt.cpu.read_raw_int(u + 0, 8);
        if (label_p) p.button_label = rt.cstr(label_p, 128);
    }
    return p;
}
void NativeAeHost::write_param_def(uint64_t addr, const GuestParam& p) {
    std::vector<uint8_t> zeros(pf::kParamDefSize, 0);
    rt.cpu.write(addr, zeros.data(), zeros.size());
    rt.cpu.write_raw_int(addr + kParamId, (uint32_t)p.param_id, 4);
    rt.cpu.write_raw_int(addr + kParamUiFlags, (uint32_t)p.ui_flags, 4);
    rt.cpu.write_raw_int(addr + kParamType, (uint32_t)p.param_type, 4);
    std::string nm = p.name.substr(0, 31);
    rt.cpu.write(addr + kParamName, (const uint8_t*)nm.c_str(), nm.size() + 1);
    rt.cpu.write_raw_int(addr + kParamFlags, (uint32_t)p.flags, 4);
    uint64_t u = addr + pf::kParamUOffset;
    std::string t = p.type_name();
    double v = p.has_value ? p.value : p.dephault;
    if (t == "FLOAT_SLIDER") {
        rt.cpu.write_raw_int(u + 0, bits64(v), 8);
        rt.cpu.write_raw_int(u + 64, bits32((float)p.dephault), 4);
        rt.cpu.write_raw_int(u + 48, bits32((float)p.valid_min), 4);
        rt.cpu.write_raw_int(u + 52, bits32((float)p.valid_max), 4);
        rt.cpu.write_raw_int(u + 56, bits32((float)p.slider_min), 4);
        rt.cpu.write_raw_int(u + 60, bits32((float)p.slider_max), 4);
    } else if (t == "SLIDER" || t == "FIXED") {
        const double unit = t == "FIXED" ? 65536.0 : 1.0;
        rt.cpu.write_raw_int(u + 0, (uint32_t)(int32_t)std::llround(v * unit), 4);
        rt.cpu.write_raw_int(u + 40, (uint32_t)(int32_t)std::llround(p.valid_min * unit), 4);
        rt.cpu.write_raw_int(u + 44, (uint32_t)(int32_t)std::llround(p.valid_max * unit), 4);
        rt.cpu.write_raw_int(u + 48, (uint32_t)(int32_t)std::llround(p.slider_min * unit), 4);
        rt.cpu.write_raw_int(u + 52, (uint32_t)(int32_t)std::llround(p.slider_max * unit), 4);
        rt.cpu.write_raw_int(u + 56, (uint32_t)(int32_t)std::llround(p.dephault * unit), 4);
    } else if (t == "CHECKBOX") {
        rt.cpu.write_raw_int(u + 0, v ? 1 : 0, 1);
        rt.cpu.write_raw_int(u + 1, p.dephault ? 1 : 0, 1);
    } else if (t == "POPUP") {
        rt.cpu.write_raw_int(u + 0, (uint32_t)(int32_t)v, 4);
        rt.cpu.write_raw_int(u + 6, (uint16_t)(int16_t)p.dephault, 2);
        rt.cpu.write_raw_int(u + 4, (uint16_t)(int16_t)p.num_choices, 2);
    } else if (t == "ANGLE") {
        rt.cpu.write_raw_int(u + 0, (uint32_t)(int32_t)(v * 65536), 4);
        rt.cpu.write_raw_int(u + 4, (uint32_t)(int32_t)(p.dephault * 65536), 4);
        rt.cpu.write_raw_int(u + 8, (uint32_t)(int32_t)(p.valid_min * 65536), 4);
        rt.cpu.write_raw_int(u + 12, (uint32_t)(int32_t)(p.valid_max * 65536), 4);
    } else if (t == "COLOR") {
        const double vals[4] = {p.has_value ? p.value : p.dephault,
                                p.has_value ? p.value2 : p.dephault2,
                                p.has_value ? p.value3 : p.dephault3,
                                p.has_value ? p.value4 : p.dephault4};
        const double defs[4] = {p.dephault, p.dephault2, p.dephault3,
                                p.dephault4};
        for (int i = 0; i < 4; i++) {
            rt.cpu.write_raw_int(u + i,
                (uint32_t)std::clamp(std::lround(vals[i]), 0L, 255L), 1);
            rt.cpu.write_raw_int(u + 4 + i,
                (uint32_t)std::clamp(std::lround(defs[i]), 0L, 255L), 1);
        }
    } else if (t == "POINT") {
        rt.cpu.write_raw_int(u + 0, (uint32_t)(int32_t)(v * 65536), 4);
        rt.cpu.write_raw_int(u + 4,
            (uint32_t)(int32_t)((p.has_value ? p.value2 : p.dephault2) * 65536), 4);
        rt.cpu.write_raw_int(u + 8, (uint32_t)(int32_t)(p.dephault * 65536), 4);
        rt.cpu.write_raw_int(u + 12,
            (uint32_t)(int32_t)(p.dephault2 * 65536), 4);
    } else if (t == "BUTTON") {
        // labelP points into the union tail holding the text.
        std::string label = p.button_label.substr(0, 96);
        rt.cpu.write(u + 16, (const uint8_t*)label.c_str(),
                     label.size() + 1);
        rt.cpu.write_raw_int(u + 0, u + 16, 8);
    }
}
void NativeAeHost::write_layer_def(uint64_t addr, uint64_t data, int w, int h,
                                   int rowbytes, int flags) {
    std::vector<uint8_t> zeros(pf::kLayerDefSize, 0);
    rt.cpu.write(addr, zeros.data(), zeros.size());
    rt.cpu.write_raw_int(addr + kLayerFlags, (uint32_t)flags, 4);
    rt.cpu.write_raw_int(addr + kLayerData, data, 8);
    rt.cpu.write_raw_int(addr + kLayerRowbytes, (uint32_t)rowbytes, 4);
    rt.cpu.write_raw_int(addr + kLayerWidth, (uint32_t)w, 4);
    rt.cpu.write_raw_int(addr + kLayerHeight, (uint32_t)h, 4);
    rt.cpu.write_raw_int(addr + kLayerExtent + 8, (uint32_t)w, 4);
    rt.cpu.write_raw_int(addr + kLayerExtent + 12, (uint32_t)h, 4);
    rt.cpu.write_raw_int(addr + kLayerPar, 1, 4);
    rt.cpu.write_raw_int(addr + kLayerPar + 4, 1, 4);
}
void NativeAeHost::refresh_in_data() {
    std::vector<uint8_t> zeros(1024, 0);
    rt.cpu.write(in_addr_, zeros.data(), 1024);
    auto inter = rt.cpu.read(inter_addr_, 8 * 22);
    rt.cpu.write(in_addr_, inter.data(), inter.size());
    auto w32 = [&](int off, uint32_t v) { rt.cpu.write_raw_int(in_addr_ + off, v, 4); };
    auto w64 = [&](int off, uint64_t v) { rt.cpu.write_raw_int(in_addr_ + off, v, 8); };
    w64(kInUtils, utils_addr_);
    w64(kInEffectRef, effect_ref_);
    w32(kInQuality, 1);
    rt.cpu.write_raw_int(in_addr_ + kInVersion, 13, 2);
    rt.cpu.write_raw_int(in_addr_ + kInVersion + 2, 28, 2);
    w32(kInApplId, appl == "Premiere" ? pf::kApplIdPremiere
                                      : pf::kApplIdAfterEffects);
    w32(kInNumParams, (uint32_t)params.size());
    w32(kInCurrentTime,
        (uint32_t)(int32_t)std::llround(time_seconds * 30.0));
    w32(kInTimeStep, 1);
    w32(kInTotalTime, 300);
    w32(kInLocalStep, 1);
    w32(kInTimeScale, 30);
    w32(kInWidth, (uint32_t)width);
    w32(kInHeight, (uint32_t)height);
    w32(kInExtent + 8, (uint32_t)width);
    w32(kInExtent + 12, (uint32_t)height);
    for (int off : {kInDownX, kInDownY, kInPar}) {
        w32(off, 1);
        w32(off + 4, 1);
    }
    w64(kInGlobal, global_data_);
    w64(kInSequence, sequence_data_);
    w64(kInFrame, frame_data_);
    w64(kInPicaBasic, basic_suite_addr_);
}
void NativeAeHost::read_out_data() {
    out.my_version = (uint32_t)rt.cpu.read_raw_int(out_addr_ + kOutMyVersion, 4);
    out.num_params = s32(rt.cpu.read_raw_int(out_addr_ + kOutNumParams, 4));
    out.out_flags = (uint32_t)rt.cpu.read_raw_int(out_addr_ + kOutFlags, 4);
    out.out_flags2 = (uint32_t)rt.cpu.read_raw_int(out_addr_ + kOutFlags2, 4);
    out.width = s32(rt.cpu.read_raw_int(out_addr_ + kOutWidth, 4));
    out.height = s32(rt.cpu.read_raw_int(out_addr_ + kOutHeight, 4));
    auto raw = rt.cpu.read(out_addr_ + kOutReturnMsg, 256);
    out.return_msg = std::string((const char*)raw.data(),
                                 strnlen((const char*)raw.data(), 256));
    global_data_ = rt.cpu.read_raw_int(out_addr_ + kOutGlobal, 8);
    sequence_data_ = rt.cpu.read_raw_int(out_addr_ + kOutSequence, 8);
    frame_data_ = rt.cpu.read_raw_int(out_addr_ + kOutFrame, 8);
}
void NativeAeHost::materialise_params() {
    for (size_t i = 0; i < params.size(); ++i) {
        write_param_def(params[i].addr, params[i]);
        if (i == 0 && has_input_)
            write_layer_def(params[i].addr + pf::kParamUOffset, in_data_ptr_,
                            in_w_, in_h_, in_rb_, in_flags_);
        rt.cpu.write_raw_int(params_addr_ + 8 * i, params[i].addr, 8);
    }
}
PfOut NativeAeHost::send(const std::string& cmd_name, uint64_t output_addr,
                         uint64_t extra) {
    auto it = cmd_map().find(cmd_name);
    if (it == cmd_map().end()) throw std::runtime_error("unknown PF cmd " + cmd_name);
    if ((cmd_name == "GPU_DEVICE_SETUP" ||
         cmd_name == "GPU_DEVICE_SETDOWN" ||
         cmd_name == "SMART_RENDER_GPU") &&
        gpu_framework == "NONE")
        throw std::runtime_error(
            cmd_name + ": this host offers no GPU device "
            "(what_gpu=NONE); GPU selectors are never sent and "
            "the guest renders on CPU");
    int cmd = it->second;
    if (cmd_name == "PARAMS_SETUP") {
        params.resize(1);
        collecting_ = true;
    }
    refresh_in_data();
    std::vector<uint8_t> zeros(1024, 0);
    rt.cpu.write(out_addr_, zeros.data(), 1024);
    materialise_params();
    uint64_t err;
    try {
        err = rt.call_guest(effect_main,
                            {(uint64_t)cmd, in_addr_, out_addr_, params_addr_,
                             output_addr, extra});
    } catch (...) {
        collecting_ = false;
        throw;
    }
    collecting_ = false;
    call_log.push_back(cmd_name);
    read_out_data();
    if (cmd_name == "GLOBAL_SETUP" ||
        cmd_name == "QUERY_DYNAMIC_FLAGS") {
        global_out_flags = out.out_flags;
        global_out_flags2 = out.out_flags2;
        global_setup_done_ = true;
        gpu_declared_f32 =
            out.out_flags2 & pf::kOutFlag2SupportsGpuRenderF32;
        gpu_declared_directx =
            out.out_flags2 & pf::kOutFlag2SupportsDirectxRendering;
    }
    if (err & 0xFFFFFFFFull)
        throw std::runtime_error("guest EffectMain PF_Err " +
                                 std::to_string(err & 0xFFFFFFFFull) +
                                 " for " + cmd_name);
    if (cmd_name == "PARAMS_SETUP" && out.num_params &&
        out.num_params != (int)params.size())
        throw std::runtime_error("num_params mismatch");
    return out;
}
std::string NativeAeHost::about() { return send("ABOUT").return_msg; }
PfOut NativeAeHost::global_setup() {
    PfOut o = send("GLOBAL_SETUP");
    global_out_flags2 = o.out_flags2;
    global_setup_done_ = true;
    gpu_declared_f32 = o.out_flags2 & pf::kOutFlag2SupportsGpuRenderF32;
    gpu_declared_directx =
        o.out_flags2 & pf::kOutFlag2SupportsDirectxRendering;
    return o;
}
GpuFallbackReport NativeAeHost::gpu_fallback_report() const {
    // GPU contract report, both modes, mirroring
    // native_host.NativeAEHost.gpu_fallback_report().  Public
    // SDK guide handshake: (1) SUPPORTS_GPU_RENDER_F32 in
    // GLOBAL_SETUP/PiPL, (2) guest accepts a framework in
    // GPU_DEVICE_SETUP by setting that flag again, (3)
    // GPU_RENDER_POSSIBLE in every SMART_PRE_RENDER; then frames
    // arrive as SMART_RENDER_GPU with GPU-resident worlds
    // (data == NULL, buffers via GetGPUWorldData).
    //
    // Default mode (gpu_framework "NONE"): no device is
    // offered, what_gpu is always NONE, gpu_data NULL, GPU
    // selectors are never sent, and the GPU device suite is not
    // served (recorded in missing_suites) -- the documented
    // opt-out outcome, so a conforming guest renders on CPU.
    //
    // Emulated mode (gpu_framework "OPENCL"): an emulated
    // OpenCL device (NOT a real GPU) is offered; setup/setdown
    // selectors are sent, the GPU suite is served, and a guest
    // that accepts + claims GPU_RENDER_POSSIBLE renders through
    // SMART_RENDER_GPU with its own OpenCL kernels intercepted
    // and executed in the documented subset on the host CPU.  A
    // guest that declines, or whose kernels are outside the
    // subset (clBuildProgram fails), renders on CPU.  CUDA/
    // Metal/DirectX kernels are not interceptable here and are
    // never faked.
    GpuFallbackReport r;
    r.declared_gpu_render_f32 = gpu_declared_f32;
    r.declared_directx = gpu_declared_directx;
    r.offered_framework = gpu_framework;
    r.gpu_setup_done = gpu_setup_done;
    r.gpu_accepted = gpu_accepted;
    for (auto& c : call_log)
        if (c == "GPU_DEVICE_SETUP" || c == "GPU_DEVICE_SETDOWN" ||
            c == "SMART_RENDER_GPU")
            r.gpu_selectors_sent.push_back(c);
    r.gpu_render_possible_claims = gpu_render_possible_claims;
    r.gpu_suite_requests = gpu_suite_requests;
    r.gpu_world_pixel_formats = gpu_world_pixel_formats;
    if (gpu_device) r.emulated_device = gpu_device->report();
    r.render_path = last_render_path;
    return r;
}
GpuFallbackReport NativeAeHost::gpu_device_setup() {
    if (gpu_framework == "NONE")
        throw std::runtime_error(
            "GPU_DEVICE_SETUP: this host offers no GPU device "
            "(what_gpu=NONE); the guest renders on CPU");
    if (gpu_setup_done) return gpu_fallback_report();
    uint64_t setup_input = rt.alloc(16);
    rt.cpu.write_raw_int(setup_input, (uint32_t)pf::kGpuFrameworkOpenCl,
                         4);
    rt.cpu.write_raw_int(setup_input + 4, 0, 4);  // device_index
    uint64_t setup_output = rt.alloc(16);
    std::vector<uint8_t> zeros(16, 0);
    rt.cpu.write_raw(setup_output, zeros.data(), zeros.size());
    uint64_t extra = rt.alloc(16);
    rt.cpu.write_raw_int(extra, setup_input, 8);
    rt.cpu.write_raw_int(extra + 8, setup_output, 8);
    PfOut setup_out = send("GPU_DEVICE_SETUP", 0, extra);
    gpu_setup_done = true;
    gpu_data = rt.cpu.read_raw_int(setup_output, 8);
    gpu_accepted =
        setup_out.out_flags2 & pf::kOutFlag2SupportsGpuRenderF32;
    if (!gpu_accepted) gpu_data = 0;
    return gpu_fallback_report();
}
GpuFallbackReport NativeAeHost::gpu_device_setdown() {
    if (!gpu_setup_done) return gpu_fallback_report();
    uint64_t extra = rt.alloc(16);
    std::vector<uint8_t> zeros(16, 0);
    rt.cpu.write_raw(extra, zeros.data(), zeros.size());
    // GPU_SETDOWN_INPUT: gpu_data +0, what_gpu +8, device_index +12.
    rt.cpu.write_raw_int(extra, gpu_data, 8);
    rt.cpu.write_raw_int(extra + 8, (uint32_t)pf::kGpuFrameworkOpenCl,
                         4);
    rt.cpu.write_raw_int(extra + 12, 0, 4);
    try {
        send("GPU_DEVICE_SETDOWN", 0, extra);
    } catch (...) {
        gpu_setup_done = false;
        gpu_accepted = false;
        gpu_data = 0;
        throw;
    }
    gpu_setup_done = false;
    gpu_accepted = false;
    gpu_data = 0;
    return gpu_fallback_report();
}
const std::vector<GuestParam>& NativeAeHost::params_setup() {
    send("PARAMS_SETUP");
    return params;
}
void NativeAeHost::set_param(const std::string& name, double value) {
    for (auto& p : params)
        if (p.name == name) {
            p.value = value;
            p.has_value = true;
            return;
        }
    throw std::runtime_error("no param " + name);
}
void NativeAeHost::set_param_at(int index, const double v[4]) {
    if (index <= 0 || index >= (int)params.size()) return;
    GuestParam& p = params[index];
    std::string t = p.type_name();
    if (t == "COLOR") {
        // Host colour components are a,r,g,b in 0..1; guest is u8.
        p.value = std::clamp(v[0], 0.0, 1.0) * 255.0;
        p.value2 = std::clamp(v[1], 0.0, 1.0) * 255.0;
        p.value3 = std::clamp(v[2], 0.0, 1.0) * 255.0;
        p.value4 = std::clamp(v[3], 0.0, 1.0) * 255.0;
    } else if (t == "POINT") {
        p.value = v[0];
        p.value2 = v[1];
    } else if (t == "POPUP") {
        // Host choice properties are 0-based; PF popup is 1-based.
        p.value = std::llround(v[0]) + 1;
    } else {
        p.value = v[0];
    }
    p.has_value = true;
}
std::vector<uint8_t> NativeAeHost::smart_render_raw(
        const uint8_t* data, size_t size, int w, int h, int px_size,
        int bitdepth, int world_flags) {
    // SmartFX: SMART_PRE_RENDER (checkout_layer) then SMART_RENDER
    // (checkout_layer_pixels/checkout_output).  Layouts measured
    // against the real Flinch .aex (see native_host.py smart_render
    // for the field-by-field notes).
    width = w;
    height = h;
    int rowbytes = w * px_size;
    uint64_t in_data = rt.alloc(rowbytes * h);
    uint64_t out_data = rt.alloc(rowbytes * h);
    rt.cpu.write(in_data, data,
                 std::min<size_t>(size, (size_t)rowbytes * h));
    // Emulated-GPU mode: offer the device before pre-render if
    // the guest declared GPU F32 and setup has not run yet.
    // Decline / build failure leaves gpu_accepted false and this
    // frame renders on CPU (mirrors native_host.py).
    if (gpu_framework != "NONE" && !gpu_setup_done && gpu_declared_f32)
        gpu_device_setup();
    bool gpu_offered = gpu_framework != "NONE" && gpu_accepted;
    // Route state shared with the checkout callbacks below (they
    // outlive this frame in the trampoline table, so it is
    // shared-owned, not stack-captured).
    struct Route {
        bool gpu = false;
        uint64_t in_mem = 0, out_mem = 0;
        std::vector<uint64_t> worlds;
    };
    auto route = std::make_shared<Route>();
    has_input_ = true;
    in_data_ptr_ = gpu_offered ? 0 : in_data;
    in_w_ = w; in_h_ = h;
    in_rb_ = gpu_offered ? w * 16 : rowbytes;
    in_flags_ = gpu_offered ? 3 : world_flags;
    auto w32 = [this](uint64_t a, int32_t v) {
        rt.cpu.write_raw_int(a, (uint32_t)v, 4);
    };
    auto write_request = [&](uint64_t a) {
        std::vector<uint8_t> zeros(64, 0);
        rt.cpu.write(a, zeros.data(), 64);
        w32(a, 0); w32(a + 4, 0); w32(a + 8, w); w32(a + 12, h);
        w32(a + 16, 0);   // field: frame
        w32(a + 20, 15);  // channel_mask ARGB
    };
    auto checkout_layer = [this, w, h, w32](X86& c, bool& hd) {
        uint64_t req = c.arg(3), result = c.arg(7);
        int rect[4] = {0, 0, w, h};
        if (req) {
            for (int i = 0; i < 4; ++i)
                rect[i] = s32(rt.cpu.read_raw_int(req + 4 * i, 4));
            rect[0] = std::max(rect[0], 0);
            rect[1] = std::max(rect[1], 0);
            rect[2] = std::min(rect[2], w);
            rect[3] = std::min(rect[3], h);
        }
        if (result) {
            std::vector<uint8_t> zeros(64, 0);
            rt.cpu.write(result, zeros.data(), 64);
            for (int base : {0, 16})
                for (int i = 0; i < 4; ++i)
                    w32(result + base + 4 * i, rect[i]);
            w32(result + 32, 1);  // par num
            w32(result + 36, 1);  // par den
            rt.cpu.write_raw_int(result + 40, 1, 1);  // solid
            w32(result + 44, w);  // ref_width
            w32(result + 48, h);  // ref_height
        }
        hd = true; return (int64_t)0;
    };
    auto checkout_world = [this, route, w, h, rowbytes](
                              uint64_t world_pp, uint64_t cpu_data,
                              uint64_t mem_token, int flags) {
        if (!world_pp) return;
        uint64_t world = rt.alloc(pf::kLayerDefSize + 64);
        if (route->gpu) {
            // GPU world: data=NULL, rowbytes=width*16 (BGRA128),
            // buffer reachable only via GetGPUWorldData.
            write_layer_def(world, 0, w, h, w * 16, 3);
            gpu_worlds[world] = {mem_token, w, h, w * 16, false};
            route->worlds.push_back(world);
        } else {
            write_layer_def(world, cpu_data, w, h, rowbytes, flags);
        }
        rt.cpu.write_raw_int(world_pp, world, 8);
    };
    auto checkout_pixels = [checkout_world, route, in_data,
                            world_flags](X86& c, bool& hd) {
        checkout_world(c.arg(2), in_data, route->in_mem, world_flags);
        hd = true; return (int64_t)0;
    };
    auto checkout_output = [checkout_world, route, out_data,
                            world_flags](X86& c, bool& hd) {
        checkout_world(c.arg(1), out_data, route->out_mem,
                       world_flags | 2);
        hd = true; return (int64_t)0;
    };
    uint64_t pre_cb = table({checkout_layer, stub("pre.GuidMixInPtr")},
                            "smart_pre_cb");
    uint64_t smart_cb = table(
        {checkout_pixels, stub("smart.checkin_layer_pixels"),
         checkout_output}, "smart_cb");
    uint64_t pre_input = rt.alloc(128), pre_output = rt.alloc(64);
    uint64_t pre_extra = rt.alloc(24);
    write_request(pre_input);
    rt.cpu.write_raw_int(pre_input + 44, (uint32_t)bitdepth, 2);
    // PF_PreRenderInput GPU tail.  NONE mode: gpu_data=NULL,
    // what_gpu=NONE -- the guest must not claim
    // GPU_RENDER_POSSIBLE and the frame renders on CPU; a claim
    // anyway is recorded, not honoured.  Emulated mode with an
    // accepted device: what_gpu=OPENCL + the guest's gpu_data.
    rt.cpu.write_raw_int(pre_input + 48, gpu_offered ? gpu_data : 0, 8);
    w32(pre_input + 56,
        gpu_offered ? pf::kGpuFrameworkOpenCl : pf::kGpuFrameworkNone);
    w32(pre_input + 60, 0);
    std::vector<uint8_t> zeros(64, 0);
    rt.cpu.write(pre_output, zeros.data(), 64);
    rt.cpu.write_raw_int(pre_extra, pre_input, 8);
    rt.cpu.write_raw_int(pre_extra + 8, pre_output, 8);
    rt.cpu.write_raw_int(pre_extra + 16, pre_cb, 8);
    send("SMART_PRE_RENDER", 0, pre_extra);
    // PF_PreRenderOutput: result_rect[4] +0, max_result_rect[4]
    // +16, solid u8 +32, reserved u8 +33, flags i16 +34,
    // pre_render_data +40, delete_func +48.  Measured with Flinch:
    // the guest writes double 1.0 bits at +16 (movups xmm6, a
    // leftover scale constant) instead of a rect, while solid/
    // data/delete land exactly on the offsets above -- guest-side
    // quirk, not a host layout offset.  Only result_rect is used.
    for (int i = 0; i < 4; ++i) {
        smart_result_rect[i] =
            s32(rt.cpu.read_raw_int(pre_output + 4 * i, 4));
        smart_max_result_rect[i] =
            s32(rt.cpu.read_raw_int(pre_output + 16 + 4 * i, 4));
    }
    smart_pre_flags =
        (int16_t)rt.cpu.read_raw_int(pre_output + 34, 2);
    // GPU_RENDER_POSSIBLE claimed while what_gpu=NONE is a guest
    // contract violation; count it and still render on CPU.
    // With an accepted emulated device the claim routes this
    // frame to SMART_RENDER_GPU (float frames only -- GPU
    // rendering is F32).
    bool gpu_claimed =
        smart_pre_flags & pf::kRenderOutputGpuRenderPossible;
    if (gpu_claimed && !gpu_offered) gpu_render_possible_claims++;
    route->gpu = gpu_offered && gpu_claimed && bitdepth == 32;
    if (route->gpu) {
        // Upload: CPU ARGB float -> device BGRA128 lanes.
        std::vector<uint8_t> argb((size_t)rowbytes * h, 0);
        std::memcpy(argb.data(), data,
                    std::min<size_t>(size, argb.size()));
        std::vector<uint8_t> bgra(argb.size());
        for (size_t i = 0; i + 16 <= argb.size(); i += 16) {
            // (a,r,g,b) -> (b,g,r,a), 4-byte lanes.
            std::memcpy(&bgra[i], &argb[i + 12], 4);
            std::memcpy(&bgra[i + 4], &argb[i + 8], 4);
            std::memcpy(&bgra[i + 8], &argb[i + 4], 4);
            std::memcpy(&bgra[i + 12], &argb[i], 4);
        }
        route->in_mem =
            gpu_device->create_buffer(bgra.size(), 0, &bgra).first;
        route->out_mem =
            gpu_device->create_buffer((uint64_t)w * h * 16).first;
    }
    in_data_ptr_ = route->gpu ? 0 : in_data;
    in_rb_ = route->gpu ? w * 16 : rowbytes;
    in_flags_ = route->gpu ? 3 : world_flags;
    uint64_t pre_render_data = rt.cpu.read_raw_int(pre_output + 40, 8);
    uint64_t delete_func = rt.cpu.read_raw_int(pre_output + 48, 8);
    uint64_t smart_input = rt.alloc(128), smart_extra = rt.alloc(16);
    write_request(smart_input);
    rt.cpu.write_raw_int(smart_input + 44, (uint32_t)bitdepth, 2);
    rt.cpu.write_raw_int(smart_input + 48, pre_render_data, 8);
    // PF_SmartRenderInput GPU tail: same contract as pre-render.
    rt.cpu.write_raw_int(smart_input + 56, route->gpu ? gpu_data : 0, 8);
    w32(smart_input + 64,
        route->gpu ? pf::kGpuFrameworkOpenCl : pf::kGpuFrameworkNone);
    w32(smart_input + 68, 0);
    rt.cpu.write_raw_int(smart_extra, smart_input, 8);
    rt.cpu.write_raw_int(smart_extra + 8, smart_cb, 8);
    last_render_path = route->gpu ? "gpu-emulated-opencl" : "cpu";
    try {
        send(route->gpu ? "SMART_RENDER_GPU" : "SMART_RENDER", 0,
             smart_extra);
    } catch (...) {
        for (uint64_t world : route->worlds) gpu_worlds.erase(world);
        has_input_ = false;
        throw;
    }
    for (uint64_t world : route->worlds) gpu_worlds.erase(world);
    if (delete_func && pre_render_data) {
        try { rt.call_guest(delete_func, {pre_render_data}); } catch (...) {}
    }
    has_input_ = false;
    if (route->gpu) {
        // Download: device BGRA128 -> CPU ARGB float bytes.
        const std::vector<uint8_t>* dev =
            gpu_device->buffer_data(route->out_mem);
        std::vector<uint8_t> bgra((size_t)w * h * 16, 0);
        if (dev)
            std::memcpy(bgra.data(), dev->data(),
                        std::min(bgra.size(), dev->size()));
        std::vector<uint8_t> argb(bgra.size());
        for (size_t i = 0; i + 16 <= bgra.size(); i += 16) {
            std::memcpy(&argb[i], &bgra[i + 12], 4);
            std::memcpy(&argb[i + 4], &bgra[i + 8], 4);
            std::memcpy(&argb[i + 8], &bgra[i + 4], 4);
            std::memcpy(&argb[i + 12], &bgra[i], 4);
        }
        gpu_device->release(route->in_mem);
        gpu_device->release(route->out_mem);
        rt.free_mem(in_data);
        rt.free_mem(out_data);
        return argb;
    }
    auto raw = rt.cpu.read(out_data, rowbytes * h);
    rt.free_mem(in_data);
    rt.free_mem(out_data);
    return raw;
}
std::vector<float> NativeAeHost::smart_render(
        const std::vector<float>& pixels, int w, int h) {
    auto raw = smart_render_raw((const uint8_t*)pixels.data(),
                                pixels.size() * 4, w, h, 16, 32, 1);
    std::vector<float> result(w * h * 4);
    std::memcpy(result.data(), raw.data(),
                std::min(raw.size(), result.size() * 4));
    return result;
}
std::vector<uint8_t> NativeAeHost::smart_render8(
        const std::vector<uint8_t>& pixels, int w, int h) {
    return smart_render_raw(pixels.data(), pixels.size(), w, h, 4, 8, 0);
}
std::vector<uint8_t> NativeAeHost::legacy_render_raw(
        const uint8_t* data, size_t size, int w, int h, int px_size,
        int world_flags, bool bottom_up) {
    // bottom_up models Premiere worlds: data points at the last
    // row, rowbytes negative; guest addresses data + y*rowbytes.
    width = w;
    height = h;
    int rowbytes = w * px_size;
    uint64_t in_base = rt.alloc(rowbytes * h);
    uint64_t out_base = rt.alloc(rowbytes * h);
    if (bottom_up) {
        for (int y = 0; y < h; ++y) {
            size_t off = (size_t)y * rowbytes;
            if (off < size)
                rt.cpu.write(in_base + (h - 1 - y) * rowbytes,
                             data + off,
                             std::min<size_t>(rowbytes, size - off));
        }
    } else {
        rt.cpu.write(in_base, data,
                     std::min<size_t>(size, (size_t)rowbytes * h));
    }
    uint64_t in_data = bottom_up ? in_base + (h - 1) * rowbytes
                                 : in_base;
    int in_rb = bottom_up ? -rowbytes : rowbytes;
    has_input_ = true;
    in_data_ptr_ = in_data;
    in_w_ = w; in_h_ = h; in_rb_ = in_rb; in_flags_ = world_flags;
    send("FRAME_SETUP");
    int out_w = out.width ? out.width : w;
    int out_h = out.height ? out.height : h;
    int out_rb_abs = out_w * px_size;
    if (out_w != w || out_h != h) {
        rt.free_mem(out_base);
        out_base = rt.alloc(out_rb_abs * out_h);
    }
    uint64_t out_data = bottom_up
        ? out_base + (out_h - 1) * out_rb_abs : out_base;
    int out_rb = bottom_up ? -out_rb_abs : out_rb_abs;
    write_layer_def(output_addr_, out_data, out_w, out_h, out_rb,
                    world_flags | 2);
    try {
        send("RENDER", output_addr_);
    } catch (...) {
        try { send("FRAME_SETDOWN", output_addr_); } catch (...) {}
        has_input_ = false;
        throw;
    }
    send("FRAME_SETDOWN", output_addr_);
    has_input_ = false;
    std::vector<uint8_t> raw;
    if (bottom_up) {
        for (int y = 0; y < out_h; ++y) {
            auto row = rt.cpu.read(
                out_base + (out_h - 1 - y) * out_rb_abs, out_rb_abs);
            raw.insert(raw.end(), row.begin(), row.end());
        }
    } else {
        raw = rt.cpu.read(out_base, out_rb_abs * out_h);
    }
    rt.free_mem(in_base);
    rt.free_mem(out_base);
    return raw;
}
std::vector<float> NativeAeHost::render(const std::vector<float>& pixels,
                                        int w, int h) {
    // A guest without FLOAT_COLOR_AWARE is an 8bpc effect; the
    // real host converts the frame instead of handing it float
    // pixels it would misread as bytes (MSX1PaletteQuantizer).
    if (!(global_out_flags2 & pf::kOutFlag2FloatColorAware) &&
        global_setup_done_) {
        std::vector<uint8_t> in8(pixels.size());
        for (size_t i = 0; i < pixels.size(); ++i) {
            float v = pixels[i] * 255.0f + 0.5f;
            in8[i] = (uint8_t)std::max(0.0f, std::min(255.0f, v));
        }
        auto out8 = render8(in8, w, h);
        std::vector<float> result(out8.size());
        for (size_t i = 0; i < out8.size(); ++i)
            result[i] = out8[i] / 255.0f;
        return result;
    }
    if (appl == "AE" &&
        (global_out_flags2 & pf::kOutFlag2SupportsSmartRender))
        return smart_render(pixels, w, h);
    auto raw = legacy_render_raw((const uint8_t*)pixels.data(),
                                 pixels.size() * 4, w, h, 16, 1);
    std::vector<float> result(raw.size() / 4);
    std::memcpy(result.data(), raw.data(), raw.size());
    return result;
}
std::vector<uint8_t> NativeAeHost::render8(
        const std::vector<uint8_t>& pixels, int w, int h) {
    if (appl == "AE" &&
        (global_out_flags2 & pf::kOutFlag2SupportsSmartRender))
        return smart_render8(pixels, w, h);
    return legacy_render_raw(pixels.data(), pixels.size(), w, h, 4, 0);
}
std::vector<uint16_t> NativeAeHost::smart_render16(
        const std::vector<uint16_t>& pixels, int w, int h) {
    auto raw = smart_render_raw((const uint8_t*)pixels.data(),
                                pixels.size() * 2, w, h, 8, 16, 1);
    std::vector<uint16_t> result(w * h * 4);
    std::memcpy(result.data(), raw.data(),
                std::min(raw.size(), result.size() * 2));
    return result;
}
std::vector<uint16_t> NativeAeHost::render16(
        const std::vector<uint16_t>& pixels, int w, int h) {
    // Non-DEEP guest: host converts 16->8->16 (mirrors Python).
    if (global_setup_done_ &&
        !(global_out_flags & pf::kOutFlagDeepColorAware)) {
        std::vector<uint8_t> in8(pixels.size());
        for (size_t i = 0; i < pixels.size(); ++i)
            in8[i] = (uint8_t)std::clamp(
                std::lround(pixels[i] * 255.0 / pf::kMaxChan16),
                0L, 255L);
        auto out8 = render8(in8, w, h);
        std::vector<uint16_t> result(out8.size());
        for (size_t i = 0; i < out8.size(); ++i)
            result[i] = (uint16_t)std::lround(
                out8[i] * (double)pf::kMaxChan16 / 255.0);
        return result;
    }
    if (appl == "AE" &&
        (global_out_flags2 & pf::kOutFlag2SupportsSmartRender))
        return smart_render16(pixels, w, h);
    auto raw = legacy_render_raw((const uint8_t*)pixels.data(),
                                 pixels.size() * 2, w, h, 8, 1);
    std::vector<uint16_t> result(raw.size() / 2);
    std::memcpy(result.data(), raw.data(), raw.size());
    return result;
}
std::vector<uint8_t> NativeAeHost::premiere_render_raw(
        const uint8_t* data, size_t size, int w, int h,
        int bitdepth) {
    if (appl != "Premiere")
        throw std::runtime_error(
            "premiere_render needs appl=Premiere (set before "
            "global_setup so the guest can register formats)");
    uint32_t fmt = bitdepth == 8 ? pf::kPixelFormatBgra8
                   : bitdepth == 16 ? pf::kPixelFormatBgra16
                                    : pf::kPixelFormatBgra32;
    int px_size = bitdepth == 8 ? 4 : bitdepth == 16 ? 8 : 16;
    int flags = bitdepth == 8 ? 0 : 1;
    bool registered = std::find(premiere_pixel_formats.begin(),
                                premiere_pixel_formats.end(), fmt) !=
                      premiere_pixel_formats.end();
    if (registered) {
        last_premiere_path = "bgra-direct";
        return legacy_render_raw(data, size, w, h, px_size, flags,
                                 true);
    }
    // Convert BGRA -> ARGB (channel rotation), render, convert back.
    last_premiere_path = "argb-converted";
    std::vector<uint8_t> argb(data, data + size);
    int lane = px_size / 4;
    for (size_t i = 0; i + px_size <= argb.size(); i += px_size) {
        std::vector<uint8_t> px(argb.begin() + i,
                                argb.begin() + i + px_size);
        // (b,g,r,a) -> (a,r,g,b)
        std::memcpy(&argb[i], &px[3 * lane], lane);
        std::memcpy(&argb[i + lane], &px[2 * lane], lane);
        std::memcpy(&argb[i + 2 * lane], &px[lane], lane);
        std::memcpy(&argb[i + 3 * lane], &px[0], lane);
    }
    auto raw = legacy_render_raw(argb.data(), argb.size(), w, h,
                                 px_size, flags);
    for (size_t i = 0; i + px_size <= raw.size(); i += px_size) {
        std::vector<uint8_t> px(raw.begin() + i,
                                raw.begin() + i + px_size);
        // (a,r,g,b) -> (b,g,r,a)
        std::memcpy(&raw[i], &px[3 * lane], lane);
        std::memcpy(&raw[i + lane], &px[2 * lane], lane);
        std::memcpy(&raw[i + 2 * lane], &px[lane], lane);
        std::memcpy(&raw[i + 3 * lane], &px[0], lane);
    }
    return raw;
}
std::vector<uint8_t> NativeAeHost::premiere_render8(
        const std::vector<uint8_t>& pixels, int w, int h) {
    return premiere_render_raw(pixels.data(), pixels.size(), w, h, 8);
}
std::vector<uint16_t> NativeAeHost::premiere_render16(
        const std::vector<uint16_t>& pixels, int w, int h) {
    if (global_setup_done_ &&
        !(global_out_flags & pf::kOutFlagDeepColorAware)) {
        std::vector<uint8_t> in8(pixels.size());
        for (size_t i = 0; i < pixels.size(); ++i)
            in8[i] = (uint8_t)std::clamp(
                std::lround(pixels[i] * 255.0 / pf::kMaxChan16),
                0L, 255L);
        auto out8 = premiere_render8(in8, w, h);
        std::vector<uint16_t> result(out8.size());
        for (size_t i = 0; i < out8.size(); ++i)
            result[i] = (uint16_t)std::lround(
                out8[i] * (double)pf::kMaxChan16 / 255.0);
        return result;
    }
    auto raw = premiere_render_raw((const uint8_t*)pixels.data(),
                                   pixels.size() * 2, w, h, 16);
    std::vector<uint16_t> result(raw.size() / 2);
    std::memcpy(result.data(), raw.data(), raw.size());
    return result;
}
std::vector<float> NativeAeHost::premiere_render32(
        const std::vector<float>& pixels, int w, int h) {
    if (global_setup_done_ &&
        !(global_out_flags2 & pf::kOutFlag2FloatColorAware)) {
        std::vector<uint8_t> in8(pixels.size());
        for (size_t i = 0; i < pixels.size(); ++i)
            in8[i] = (uint8_t)std::clamp(
                std::lround(pixels[i] * 255.0f), 0L, 255L);
        auto out8 = premiere_render8(in8, w, h);
        std::vector<float> result(out8.size());
        for (size_t i = 0; i < out8.size(); ++i)
            result[i] = out8[i] / 255.0f;
        return result;
    }
    auto raw = premiere_render_raw((const uint8_t*)pixels.data(),
                                   pixels.size() * 4, w, h, 32);
    std::vector<float> result(raw.size() / 4);
    std::memcpy(result.data(), raw.data(), raw.size());
    return result;
}
std::vector<int> NativeAeHost::readback_changed_params() {
    std::vector<int> changed;
    for (size_t i = 1; i < params.size(); ++i) {
        if (!params[i].addr) continue;
        int change_flags =
            s32(rt.cpu.read_raw_int(params[i].addr + 4, 4));
        GuestParam fresh = parse_param_def(params[i].addr);
        params[i].ui_flags = fresh.ui_flags;
        if (change_flags & pf::kChangeFlagChangedValue) {
            params[i].value = fresh.value;
            params[i].value2 = fresh.value2;
            params[i].value3 = fresh.value3;
            params[i].value4 = fresh.value4;
            params[i].has_value = fresh.has_value;
            changed.push_back((int)i);
        }
    }
    return changed;
}
std::pair<bool, std::vector<int>> NativeAeHost::user_changed_param(
        int index) {
    if (index <= 0 || index >= (int)params.size())
        throw std::out_of_range("user_changed_param index");
    if (!(params[index].flags & pf::kParamFlagSupervise))
        return {false, {}};
    uint64_t extra = rt.alloc(16);
    std::vector<uint8_t> zeros(16, 0);
    rt.cpu.write(extra, zeros.data(), zeros.size());
    rt.cpu.write_raw_int(extra, (uint32_t)index, 4);
    send("USER_CHANGED_PARAM", 0, extra);
    return {true, readback_changed_params()};
}
std::pair<bool, std::vector<int>> NativeAeHost::press_button(
        const std::string& name) {
    for (size_t i = 0; i < params.size(); ++i)
        if (params[i].name == name) return user_changed_param((int)i);
    throw std::runtime_error("no param " + name);
}
std::vector<int> NativeAeHost::update_params_ui() {
    // Only sent when the guest declared SEND_UPDATE_PARAMS_UI.
    if (!(global_out_flags & pf::kOutFlagSendUpdateParamsUi))
        return {};
    send("UPDATE_PARAMS_UI");
    return readback_changed_params();
}
EventResult NativeAeHost::send_event(int e_type, int param_index,
                                     const int rect[4],
                                     const int mouse[2]) {
    EventResult r;
    if (!custom_ui ||
        !(custom_ui->events & pf::kCustomEFlagEffect))
        return r;
    static const int kRect[4] = {0, 0, 64, 32};
    static const int kMouse[2] = {0, 0};
    if (!rect) rect = kRect;
    if (!mouse) mouse = kMouse;
    uint64_t extra = rt.alloc(64);
    std::vector<uint8_t> zeros(64, 0);
    rt.cpu.write(extra, zeros.data(), zeros.size());
    uint64_t context = rt.alloc(64);
    rt.cpu.write_raw_int(extra + 0, context, 8);       // contextH
    rt.cpu.write_raw_int(extra + 8, (uint32_t)e_type, 4);
    rt.cpu.write_raw_int(extra + 12, (uint32_t)param_index, 4);
    for (int i = 0; i < 4; i++)
        rt.cpu.write_raw_int(extra + 16 + 4 * i, (uint32_t)rect[i], 4);
    for (int i = 0; i < 2; i++)
        rt.cpu.write_raw_int(extra + 32 + 4 * i, (uint32_t)mouse[i], 4);
    rt.cpu.write_raw_int(extra + 40, 1, 4);            // effect_win
    size_t before = swatches.size();
    send("EVENT", 0, extra);
    int out_flags = s32(rt.cpu.read_raw_int(extra + 60, 4));
    r.sent = true;
    r.handled = out_flags & pf::kEoHandledEvent;
    r.changed = readback_changed_params();
    r.swatches.assign(swatches.begin() + before, swatches.end());
    return r;
}
EventResult NativeAeHost::draw_custom_ui(int param_index,
                                         const int rect[4]) {
    return send_event(pf::kEventDraw, param_index, rect);
}
void NativeAeHost::shutdown() {
    if (gpu_setup_done) {
        try { gpu_device_setdown(); } catch (...) {}
    }
    for (const char* cmd : {"SEQUENCE_SETDOWN", "GLOBAL_SETDOWN"}) {
        try { send(cmd); } catch (...) {}
    }
}

}  // namespace hostemu
