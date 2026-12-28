"""Mach-O ARM64 runtime: load a .plugin/.dylib into the AArch64
interpreter, resolve dyld binds/chained fixups to host trampolines,
and drive guest code (EffectMain via native_host.NativeAEHost).

This is the ARM64 counterpart of pe_runtime.py.  The guest binary
runs in arm64_min.ARM64CPU; imports land on trampoline addresses and
execute as Python here.  Imports we cannot serve return 0 and are
recorded in ``missing_imports`` (strict mode raises instead) -- that
list, plus missing ObjC methods and UnsupportedInstruction sites, is
the honest distance metric for a given binary.

Covered host surface:
  * dyld: chained fixups (formats 1/2/3/6 incl. auth entries,
    resolved to plain pointers), classic bind/weak/lazy opcodes,
    threaded binds, export trie + symbol table exports, module
    initialisers (__mod_init_func pointers and __init_offsets),
    dlopen/dlsym against the loaded image, _dyld_* image queries.
  * TLS: Darwin TLV descriptors (__thread_vars + __tlv_bootstrap)
    with a per-thread template copy; TPIDR_EL0 points at a per-
    thread control block; switch_thread() models another thread's
    TLS/TPIDR (the interpreter itself is single-threaded, so guest
    threads are not concurrently scheduled -- pthread_create runs
    the start routine synchronously and is recorded).
  * PAC: identity policy (see arm64_min docstring).
  * ObjC: minimal runtime -- class registration from
    __objc_classlist (relative and absolute method lists), selref
    interning, objc_msgSend/objc_msgSendSuper/objc_alloc_init
    dispatch to guest IMPs, NSObject root-class behaviour
    (alloc/init/new/retain/release/respondsToSelector:/...),
    objc_getClass/sel_registerName/class introspection basics.
    Categories, protocols, associated objects, weak refs and
    exceptions are not modelled; unknown methods are recorded in
    ``missing_objc_methods`` and return 0.
  * libSystem subset: malloc family, string/memory, snprintf-family
    (Darwin ARM64 variadic arguments are read from the stack),
    math, stdlib conversions, qsort/bsearch with guest comparators,
    pthread key/mutex/once basics, dispatch_once, time, C++ runtime
    basics (operator new/delete, __cxa_guard_*, __cxa_atexit;
    __cxa_throw raises GuestExit -- guest C++ exceptions are not
    unwound).
"""
from __future__ import annotations

import math
import struct
import time

import macho_loader
from arm64_min import ARM64CPU, MASK64

TRAMP_BASE = 0x7F0000000000
HEAP_BASE = 0x7E8000000000
STACK_BASE = 0x7E0000000000
STACK_SIZE = 0x800000
HALT_ADDR = 0x7EFFFFF00000

# Data imports: the bind slot must point at a data object, not a code
# trampoline.  Values are initial cell contents (0 = zeroed cell).
DATA_SYMBOLS = {
    "___stack_chk_guard": 0x9E3779B97F4A7C15,
    "__objc_empty_cache": 0,
    "___CFConstantStringClassReference": 0,
    "_environ": 0,
    "___progname": 0,
    "_optind": 1,
    "_opterr": 1,
    "_optopt": 0,
    "_optarg": 0,
    "_stdin": 0, "_stdout": 0, "_stderr": 0,
    "__stdoutp": 0, "__stderrp": 0, "__stdinp": 0,
    "_errno": 0,
    "__dispatch_main_q": 0,
    "_dispatch_queue_attr_concurrent": 0,
}


class Double(float):
    """call_guest argument wrapper: pass in a d register instead of
    the default s register used for plain floats."""


class GuestExit(Exception):
    def __init__(self, code, why="exit"):
        self.code = code
        super().__init__(f"guest {why}({code})")


def _signed32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >> 31 else v


class MachORuntime:
    def __init__(self, strict_imports=False):
        self.cpu = ARM64CPU()
        self.mem = self.cpu.mem
        self.strict_imports = strict_imports
        self.missing_imports = []
        self.import_calls = []
        self.debug_output = []
        self.exports = {}
        self.image = None
        self.load_base = 0
        self.slide = 0
        self._heap_next = HEAP_BASE
        self._free_list = {}
        self._alloc_sizes = {}
        self._tramp_next = TRAMP_BASE
        self._tramp_cache = {}
        self._depth = 0
        self._atexit = []
        self._rand_state = 1
        self._start = time.time()
        self.last_fp_return = 0.0
        # TLS / threads
        self._tls_template = b""
        self._tls_descriptors = []     # guest descriptor addresses
        self._threads = {}             # tid -> {tpidr, tls, specifics}
        self._current_thread = 0
        self._pthread_keys = {}
        self._pthread_key_next = 1
        self.threads_run_synchronously = 0
        # ObjC
        self.objc_classes = {}         # name -> class record dict
        self._objc_class_by_addr = {}  # class addr -> record
        self._objc_meta_by_addr = {}   # metaclass addr -> record
        self._selectors = {}           # name -> guest selector address
        self.missing_objc_methods = []
        self._stubs = self._build_stubs()
        self._switch_thread_state(0)

    # ------------------------------------------------------------- heap
    def alloc(self, size, align=16):
        size = max(int(size), 1)
        rounded = (size + 15) // 16 * 16
        bucket = self._free_list.get(rounded)
        if bucket:
            addr = bucket.pop()
            self.mem.write(addr, bytes(rounded))
        else:
            addr = (self._heap_next + align - 1) // align * align
            self._heap_next = addr + rounded
        self._alloc_sizes[addr] = rounded
        return addr

    def free(self, addr):
        if not addr:
            return
        size = self._alloc_sizes.pop(addr, None)
        if size:
            self._free_list.setdefault(size, []).append(addr)

    def alloc_bytes(self, data, align=16):
        addr = self.alloc(len(data), align)
        self.mem.write(addr, data)
        return addr

    def alloc_cstr(self, text):
        return self.alloc_bytes(text.encode() + b"\0")

    # ------------------------------------------------------- trampolines
    def register_host(self, name, fn):
        if name in self._tramp_cache:
            return self._tramp_cache[name]
        addr = self._tramp_next
        self._tramp_next += 0x10
        self.cpu.register_host(addr, fn)
        self._tramp_cache[name] = addr
        return addr

    def _register_at(self, addr, name, fn):
        self.cpu.register_host(addr, fn)
        self._tramp_cache[name] = addr
        if addr >= self._tramp_next:
            self._tramp_next = addr + 0x10
        return addr

    # ------------------------------------------------------------- TLS
    def _switch_thread_state(self, tid):
        state = self._threads.get(tid)
        if state is None:
            tpidr = self.alloc(0x1000, 16)
            self.mem.write_int(tpidr, tpidr, 8)   # pthread self ptr
            tls = self.alloc(max(len(self._tls_template), 16), 16)
            if self._tls_template:
                self.mem.write(tls, self._tls_template)
            state = {"tpidr": tpidr, "tls": tls, "specifics": {}}
            self._threads[tid] = state
        self._current_thread = tid
        self.cpu.tpidr_el0 = state["tpidr"]
        self.cpu.tpidrro_el0 = state["tpidr"]
        return state

    def switch_thread(self, tid):
        """Model execution on another thread: fresh TLS template copy
        and TPIDR_EL0 for a new tid, preserved state for a known one.
        The interpreter remains single-threaded; this switches the
        thread-local view between guest calls."""
        return self._switch_thread_state(tid)

    @property
    def current_thread(self):
        return self._current_thread

    def _setup_tls(self, img):
        vars_sec = img.section("__DATA", "__thread_vars") or \
            img.section("__DATA_CONST", "__thread_vars")
        # template: __thread_data + __thread_bss span (either segment)
        template_secs = [s for s in img.all_sections()
                         if s.type in (macho_loader.S_THREAD_LOCAL_REGULAR,
                                       macho_loader.S_THREAD_LOCAL_ZEROFILL)]
        if template_secs:
            lo = min(s.addr for s in template_secs)
            hi = max(s.addr + s.size for s in template_secs)
            template = bytearray(hi - lo)
            for sec in template_secs:
                if not sec.is_zerofill and sec.size:
                    raw = img._raw[sec.offset:sec.offset + sec.size]
                    template[sec.addr - lo:sec.addr - lo + len(raw)] = raw
            self._tls_template = bytes(template)
            # re-initialise the main thread's block from the template
            state = self._threads[self._current_thread]
            tls = self.alloc(max(len(self._tls_template), 16), 16)
            self.mem.write(tls, self._tls_template)
            state["tls"] = tls
        self._tls_descriptors = []
        if vars_sec:
            count = vars_sec.size // 24
            for i in range(count):
                desc = vars_sec.addr + self.slide + i * 24
                self._tls_descriptors.append(desc)
                # dyld assigns the pthread key; descriptor layout is
                # {thunk, key, offset}
                self.mem.write_int(desc + 8, i + 1, 8)
        return len(self._tls_descriptors)

    # ------------------------------------------------------------ load
    def load_macho(self, data: bytes, load_base=0x100000000,
                   run_init=True, prefer="arm64"):
        img = macho_loader.parse_macho(data, prefer=prefer)
        if img.cputype != macho_loader.CPU_TYPE_ARM64:
            raise ValueError(
                f"MachORuntime needs an arm64 slice, got {img.arch}")
        self.image = img
        self.load_base = load_base
        image, base, slide, rebases_applied = img.map_image(
            load_base=load_base)
        self.slide = slide
        plan = img.binding_plan(stub_base=TRAMP_BASE)
        # Resolve each plan symbol to a trampoline / data cell /
        # ObjC class object before writing slots.
        for entry in plan:
            entry["stub_addr"] = self._resolve_import(entry["symbol"])
        binds_written = img.apply_binds(image, base, plan, slide)
        chained_report = img.resolve_chained_fixups(
            image, base, load_base, plan)
        self.mem.load(base + slide, bytes(image))
        # exports: trie offsets are from __TEXT vmaddr
        self.exports = {}
        for exp in img.exports:
            if exp.flags & macho_loader.EXPORT_SYMBOL_FLAGS_REEXPORT:
                continue
            self.exports[exp.name] = load_base + exp.address
        for sym in img.symbols:
            if not sym.is_undefined and sym.n_value and \
                    sym.name not in self.exports:
                self.exports[sym.name] = sym.n_value + slide
        tls_vars = self._setup_tls(img)
        objc_classes = self._register_objc(img)
        init_funcs = []
        if run_init:
            init_funcs = self._run_initialisers(img)
        return {
            "arch": img.arch,
            "load_base": hex(load_base),
            "slide": hex(slide),
            "exports": sorted(self.exports),
            "imports": len(plan),
            "import_symbols": [p["symbol"] for p in plan],
            "missing_imports": list(self.missing_imports),
            "rebases_applied": rebases_applied,
            "binds_written": binds_written,
            "chained_fixups": chained_report,
            "tls_descriptors": tls_vars,
            "objc_classes": objc_classes,
            "init_funcs_called": len(init_funcs),
        }

    def _run_initialisers(self, img):
        addrs = []
        sec = img.section("__DATA_CONST", "__mod_init_func") or \
            img.section("__DATA", "__mod_init_func")
        if sec:
            for i in range(sec.size // 8):
                addr = self.mem.read_int(sec.addr + self.slide + i * 8, 8)
                if addr:
                    addrs.append(addr)
        sec = img.section("__TEXT", "__init_offsets")
        if sec:
            for i in range(sec.size // 4):
                offset = self.mem.read_int(
                    sec.addr + self.slide + i * 4, 4)
                if offset:
                    addrs.append(self.load_base + offset)
        for addr in addrs:
            self.call_guest(addr, [])
        return addrs

    def resolve_export(self, name):
        if name in self.exports:
            return self.exports[name]
        for candidate in ("_" + name, name.lstrip("_")):
            if candidate in self.exports:
                return self.exports[candidate]
        return None

    def _resolve_import(self, symbol):
        if symbol.startswith("_OBJC_CLASS_$_"):
            return self._objc_external_class(symbol[len("_OBJC_CLASS_$_"):],
                                             metaclass=False)
        if symbol.startswith("_OBJC_METACLASS_$_"):
            return self._objc_external_class(
                symbol[len("_OBJC_METACLASS_$_"):], metaclass=True)
        if symbol in DATA_SYMBOLS:
            if symbol in self._tramp_cache:
                return self._tramp_cache[symbol]
            cell = self.alloc(64, 16)
            self.mem.write_int(cell, DATA_SYMBOLS[symbol], 8)
            self._tramp_cache[symbol] = cell
            return cell
        return self._import_stub(symbol)

    def _import_stub(self, symbol):
        impl = self._stubs.get(symbol)
        if impl is None:
            impl = self._stubs.get(symbol.lstrip("_"))
        if impl is None:
            if symbol not in self.missing_imports:
                self.missing_imports.append(symbol)
            if self.strict_imports:
                def impl(cpu, symbol=symbol):
                    raise RuntimeError(f"unimplemented import {symbol}")
            else:
                def impl(cpu, symbol=symbol):
                    self.import_calls.append(symbol)
                    cpu.set_ret(0)
        else:
            base_impl = impl

            def impl(cpu, symbol=symbol, base_impl=base_impl):
                self.import_calls.append(symbol)
                base_impl(cpu)
        return self.register_host(symbol, impl)

    # -------------------------------------------------------- call guest
    def call_guest(self, addr, args=(), max_steps=50_000_000):
        cpu = self.cpu
        saved_x = list(cpu.x)
        saved_q = list(cpu.q)
        saved_sp, saved_pc = cpu.sp, cpu.pc
        saved_flags = (cpu.n, cpu.z, cpu.c, cpu.v)
        saved_halted = cpu.halted
        self._depth += 1
        try:
            stack_top = STACK_BASE + STACK_SIZE - self._depth * 0x100000
            sp = (stack_top - 0x1000) & ~0xF
            cpu.sp = sp
            int_arg = fp_arg = stack_arg = 0
            for value in args:
                if isinstance(value, float):
                    if fp_arg < 8:
                        if isinstance(value, Double):
                            cpu.set_d(fp_arg, value)
                        else:
                            cpu.set_s(fp_arg, value)
                        fp_arg += 1
                    else:
                        self.mem.write(sp + stack_arg * 8,
                                       struct.pack("<d", value))
                        stack_arg += 1
                elif int_arg < 8:
                    cpu.x[int_arg] = int(value) & MASK64
                    int_arg += 1
                else:
                    self.mem.write_int(sp + stack_arg * 8,
                                       int(value), 8)
                    stack_arg += 1
            cpu.x[29] = 0
            cpu.x[30] = HALT_ADDR

            def _done(c):
                c.halted = True
                return c.pc
            previous = cpu.hosts.get(HALT_ADDR)
            cpu.hosts[HALT_ADDR] = _done
            cpu.pc = addr
            cpu.halted = False
            try:
                cpu.run(cpu.steps + max_steps)
            finally:
                if previous is None:
                    cpu.hosts.pop(HALT_ADDR, None)
                else:
                    cpu.hosts[HALT_ADDR] = previous
            result = cpu.x[0]
            self.last_fp_return = cpu.get_d(0)
            return result
        finally:
            self._depth -= 1
            cpu.x[:] = saved_x
            cpu.q[:] = saved_q
            cpu.sp, cpu.pc = saved_sp, saved_pc
            cpu.n, cpu.z, cpu.c, cpu.v = saved_flags
            cpu.halted = saved_halted

    def shutdown(self):
        for fn, arg in reversed(self._atexit):
            try:
                self.call_guest(fn, [arg])
            except Exception:
                pass
        self._atexit = []

    # ------------------------------------------------------------- misc
    def cstr(self, addr, limit=8192):
        if not addr:
            return ""
        return self.mem.read(addr, limit).split(b"\0")[0].decode(
            "utf-8", "replace")

    def format_guest(self, fmt, cpu, first=1):
        """printf-family formatting.  Darwin ARM64 passes variadic
        arguments on the stack (8-byte slots, float promoted to
        double); `first` is the count of fixed arguments."""
        out = []
        argi = 0

        def next_arg():
            nonlocal argi
            value = self.mem.read_int(cpu.sp + argi * 8, 8)
            argi += 1
            return value

        i = 0
        while i < len(fmt):
            if fmt[i] != "%":
                out.append(fmt[i])
                i += 1
                continue
            j = i + 1
            flags = ""
            while j < len(fmt) and fmt[j] in "-+ #0":
                flags += fmt[j]
                j += 1
            width = ""
            if j < len(fmt) and fmt[j] == "*":
                width = str(_signed32(next_arg()))
                j += 1
            else:
                while j < len(fmt) and fmt[j].isdigit():
                    width += fmt[j]
                    j += 1
            prec = None
            if j < len(fmt) and fmt[j] == ".":
                j += 1
                if j < len(fmt) and fmt[j] == "*":
                    prec = _signed32(next_arg())
                    j += 1
                else:
                    digits = ""
                    while j < len(fmt) and fmt[j].isdigit():
                        digits += fmt[j]
                        j += 1
                    prec = int(digits) if digits else 0
            length = ""
            while j < len(fmt) and fmt[j] in "hlzjtLq":
                length += fmt[j]
                j += 1
            if j >= len(fmt):
                break
            conv = fmt[j]
            j += 1
            if conv == "%":
                out.append("%")
                i = j
                continue
            bits = next_arg()
            long_long = "ll" in length or "z" in length or "j" in length \
                or "t" in length or "q" in length or "l" in length
            if conv in "di":
                if long_long:
                    val = bits - (1 << 64) if bits >> 63 else bits
                else:
                    val = _signed32(bits)
                spec = f"%{flags}{width}" + \
                    (f".{prec}" if prec is not None else "") + "d"
                out.append(spec % val)
            elif conv in "uxXo":
                val = bits if long_long else bits & 0xFFFFFFFF
                spec = f"%{flags}{width}" + \
                    (f".{prec}" if prec is not None else "") + conv
                out.append(spec % val)
            elif conv in "feEgGaA":
                val = struct.unpack("<d", struct.pack("<Q", bits))[0]
                spec = f"%{flags}{width}" + \
                    (f".{prec}" if prec is not None else "") + conv
                out.append(spec % val)
            elif conv == "c":
                out.append(chr(bits & 0xFF))
            elif conv == "s":
                text = self.cstr(bits) if bits else "(null)"
                if prec is not None:
                    text = text[:prec]
                out.append(text.rjust(int(width)) if width else text)
            elif conv == "p":
                out.append(f"0x{bits:x}" if bits else "0x0")
            elif conv == "n":
                if bits:
                    self.mem.write_int(bits, sum(len(x) for x in out), 4)
            else:
                out.append("%" + conv)
            i = j
        return "".join(out)

    # --------------------------------------------------------- imports
    def _farg(self, cpu, index=0, single=False):
        return cpu.get_s(index) if single else cpu.get_d(index)

    def _fret(self, cpu, value, single=False):
        if single:
            cpu.set_s(0, float(value))
        else:
            cpu.set_d(0, float(value))

    def _build_stubs(self):
        S = {}

        def stub(names):
            def deco(fn):
                for name in names.split():
                    S[name] = fn
                return fn
            return deco

        def ret_const(value):
            def fn(cpu):
                cpu.set_ret(value)
            return fn

        # memory ------------------------------------------------------
        @stub("_malloc _valloc")
        def _malloc(cpu):
            cpu.set_ret(self.alloc(cpu.x[0]))

        @stub("_calloc")
        def _calloc(cpu):
            cpu.set_ret(self.alloc(cpu.x[0] * cpu.x[1]))

        @stub("_realloc _reallocf")
        def _realloc(cpu):
            old, size = cpu.x[0], cpu.x[1]
            addr = self.alloc(size)
            if old:
                old_size = self._alloc_sizes.get(old, 0)
                self.mem.write(addr, self.mem.read(
                    old, min(size, old_size or size)))
                self.free(old)
            cpu.set_ret(addr)

        @stub("_free")
        def _free(cpu):
            self.free(cpu.x[0])
            cpu.set_ret(0)

        @stub("_posix_memalign")
        def _posix_memalign(cpu):
            addr = self.alloc(cpu.x[2], max(cpu.x[1], 16))
            self.mem.write_int(cpu.x[0], addr, 8)
            cpu.set_ret(0)

        @stub("_aligned_alloc")
        def _aligned_alloc(cpu):
            cpu.set_ret(self.alloc(cpu.x[1], max(cpu.x[0], 16)))

        @stub("_malloc_size")
        def _malloc_size(cpu):
            cpu.set_ret(self._alloc_sizes.get(cpu.x[0], 0))

        @stub("_strdup")
        def _strdup(cpu):
            cpu.set_ret(self.alloc_cstr(self.cstr(cpu.x[0])))

        @stub("_strndup")
        def _strndup(cpu):
            cpu.set_ret(self.alloc_cstr(self.cstr(cpu.x[0])[:cpu.x[1]]))

        # string / memory ---------------------------------------------
        @stub("_memcpy _memmove ___memcpy_chk ___memmove_chk")
        def _memcpy(cpu):
            dst, src, n = cpu.x[0], cpu.x[1], cpu.x[2]
            self.mem.write(dst, self.mem.read(src, n))
            cpu.set_ret(dst)

        @stub("_memset ___memset_chk _memset_pattern16")
        def _memset(cpu):
            dst, value, n = cpu.x[0], cpu.x[1] & 0xFF, cpu.x[2]
            if cpu.x[1] > 0xFF:      # memset_pattern16(dst, pattern, n)
                pattern = self.mem.read(cpu.x[1], 16)
                data = (pattern * (n // 16 + 1))[:n]
                self.mem.write(dst, data)
            else:
                self.mem.write(dst, bytes([value]) * n)
            cpu.set_ret(dst)

        @stub("_bzero")
        def _bzero(cpu):
            self.mem.write(cpu.x[0], bytes(cpu.x[1]))
            cpu.set_ret(0)

        @stub("_memcmp")
        def _memcmp(cpu):
            a = self.mem.read(cpu.x[0], cpu.x[2])
            b = self.mem.read(cpu.x[1], cpu.x[2])
            cpu.set_ret((a > b) - (a < b))

        @stub("_memchr")
        def _memchr(cpu):
            data = self.mem.read(cpu.x[0], cpu.x[2])
            idx = data.find(bytes([cpu.x[1] & 0xFF]))
            cpu.set_ret(cpu.x[0] + idx if idx >= 0 else 0)

        @stub("_strlen")
        def _strlen(cpu):
            cpu.set_ret(len(self.cstr(cpu.x[0])))

        @stub("_strcpy ___strcpy_chk")
        def _strcpy(cpu):
            raw = self.cstr(cpu.x[1]).encode() + b"\0"
            self.mem.write(cpu.x[0], raw)
            cpu.set_ret(cpu.x[0])

        @stub("_strncpy ___strncpy_chk _strlcpy")
        def _strncpy(cpu):
            n = cpu.x[2]
            raw = self.cstr(cpu.x[1]).encode()
            if len(raw) >= n and n:
                self.mem.write(cpu.x[0], raw[:n - 1] + b"\0")
            else:
                self.mem.write(cpu.x[0], raw.ljust(n, b"\0")[:n])
            cpu.set_ret(cpu.x[0])

        @stub("_strcat _strlcat")
        def _strcat(cpu):
            cur = self.cstr(cpu.x[0])
            raw = (cur + self.cstr(cpu.x[1])).encode() + b"\0"
            self.mem.write(cpu.x[0], raw)
            cpu.set_ret(cpu.x[0])

        @stub("_strncat")
        def _strncat(cpu):
            cur = self.cstr(cpu.x[0])
            raw = (cur + self.cstr(cpu.x[1])[:cpu.x[2]]).encode() + b"\0"
            self.mem.write(cpu.x[0], raw)
            cpu.set_ret(cpu.x[0])

        @stub("_strcmp _strcasecmp")
        def _strcmp(cpu):
            a, b = self.cstr(cpu.x[0]), self.cstr(cpu.x[1])
            cpu.set_ret((a > b) - (a < b))

        @stub("_strncmp _strncasecmp")
        def _strncmp(cpu):
            a = self.cstr(cpu.x[0])[:cpu.x[2]]
            b = self.cstr(cpu.x[1])[:cpu.x[2]]
            cpu.set_ret((a > b) - (a < b))

        @stub("_strchr _strrchr")
        def _strchr(cpu):
            text = self.cstr(cpu.x[0])
            ch = chr(cpu.x[1] & 0xFF)
            idx = text.find(ch)
            cpu.set_ret(cpu.x[0] + idx if idx >= 0 else 0)

        @stub("_strstr")
        def _strstr(cpu):
            text, needle = self.cstr(cpu.x[0]), self.cstr(cpu.x[1])
            idx = text.find(needle)
            cpu.set_ret(cpu.x[0] + idx if idx >= 0 else 0)

        # stdio ---------------------------------------------------------
        @stub("_snprintf ___snprintf_chk")
        def _snprintf(cpu):
            text = self.format_guest(self.cstr(cpu.x[2]), cpu, first=3)
            raw = text.encode() + b"\0"
            if cpu.x[1]:
                self.mem.write(cpu.x[0], raw[:cpu.x[1]])
                if len(raw) > cpu.x[1]:
                    self.mem.write(cpu.x[0] + cpu.x[1] - 1, b"\0")
            cpu.set_ret(len(text))

        @stub("_vsnprintf")
        def _vsnprintf(cpu):
            # va_list on Darwin ARM64 is a stack pointer to the args;
            # format_guest reads from cpu.sp, so temporarily move it.
            saved_sp = cpu.sp
            cpu.sp = cpu.x[3]
            try:
                text = self.format_guest(self.cstr(cpu.x[2]), cpu, first=3)
            finally:
                cpu.sp = saved_sp
            raw = text.encode() + b"\0"
            if cpu.x[1]:
                self.mem.write(cpu.x[0], raw[:cpu.x[1]])
            cpu.set_ret(len(text))

        @stub("_sprintf ___sprintf_chk")
        def _sprintf(cpu):
            text = self.format_guest(self.cstr(cpu.x[1]), cpu, first=2)
            self.mem.write(cpu.x[0], text.encode() + b"\0")
            cpu.set_ret(len(text))

        @stub("_printf")
        def _printf(cpu):
            text = self.format_guest(self.cstr(cpu.x[0]), cpu, first=1)
            self.debug_output.append(text)
            cpu.set_ret(len(text))

        @stub("_fprintf")
        def _fprintf(cpu):
            text = self.format_guest(self.cstr(cpu.x[1]), cpu, first=2)
            self.debug_output.append(text)
            cpu.set_ret(len(text))

        @stub("_puts")
        def _puts(cpu):
            text = self.cstr(cpu.x[0])
            self.debug_output.append(text + "\n")
            cpu.set_ret(len(text) + 1)

        @stub("_putchar")
        def _putchar(cpu):
            self.debug_output.append(chr(cpu.x[0] & 0xFF))
            cpu.set_ret(cpu.x[0] & 0xFF)

        @stub("_fwrite")
        def _fwrite(cpu):
            cpu.set_ret(cpu.x[2])     # discard, report written

        @stub("_fputs _fputc")
        def _fputs(cpu):
            cpu.set_ret(0)

        # math ----------------------------------------------------------
        def math1(fn, single=False):
            def impl(cpu):
                try:
                    value = fn(self._farg(cpu, 0, single))
                except (ValueError, OverflowError):
                    value = float("nan")
                self._fret(cpu, value, single)
            return impl

        def math2(fn, single=False):
            def impl(cpu):
                try:
                    value = fn(self._farg(cpu, 0, single),
                               self._farg(cpu, 1, single))
                except (ValueError, OverflowError, ZeroDivisionError):
                    value = float("nan")
                self._fret(cpu, value, single)
            return impl

        for name, fn in (("sqrt", math.sqrt), ("sin", math.sin),
                         ("cos", math.cos), ("tan", math.tan),
                         ("asin", math.asin), ("acos", math.acos),
                         ("atan", math.atan), ("exp", math.exp),
                         ("exp2", lambda x: 2.0 ** x), ("log", math.log),
                         ("log2", math.log2), ("log10", math.log10),
                         ("fabs", abs), ("floor", math.floor),
                         ("ceil", math.ceil), ("round", round),
                         ("trunc", math.trunc), ("sinh", math.sinh),
                         ("cosh", math.cosh), ("tanh", math.tanh)):
            S["_" + name] = math1(fn)
            S["_" + name + "f"] = math1(fn, single=True)
        for name, fn in (("pow", math.pow), ("atan2", math.atan2),
                         ("fmod", math.fmod), ("fmin", min),
                         ("fmax", max), ("hypot", math.hypot),
                         ("copysign", math.copysign)):
            S["_" + name] = math2(fn)
            S["_" + name + "f"] = math2(fn, single=True)

        @stub("_ldexp")
        def _ldexp(cpu):
            self._fret(cpu, math.ldexp(self._farg(cpu),
                                       _signed32(cpu.x[1])))

        @stub("_frexp")
        def _frexp(cpu):
            mant, exp = math.frexp(self._farg(cpu))
            if cpu.x[1]:
                self.mem.write_int(cpu.x[1], exp & 0xFFFFFFFF, 4)
            self._fret(cpu, mant)

        @stub("_modf")
        def _modf(cpu):
            frac, whole = math.modf(self._farg(cpu))
            if cpu.x[1]:
                self.mem.write(cpu.x[1], struct.pack("<d", whole))
            self._fret(cpu, frac)

        # stdlib --------------------------------------------------------
        @stub("_exit __exit _Exit")
        def _exit(cpu):
            raise GuestExit(_signed32(cpu.x[0]), "exit")

        @stub("_abort")
        def _abort(cpu):
            raise GuestExit(6, "abort")

        @stub("___stack_chk_fail")
        def _stack_chk_fail(cpu):
            raise GuestExit(6, "stack_chk_fail")

        @stub("_atexit")
        def _atexit(cpu):
            self._atexit.append((cpu.x[0], 0))
            cpu.set_ret(0)

        @stub("_atoi _atol")
        def _atoi(cpu):
            try:
                cpu.set_ret(int(self.cstr(cpu.x[0]).strip() or "0"))
            except ValueError:
                cpu.set_ret(0)

        @stub("_atof")
        def _atof(cpu):
            try:
                self._fret(cpu, float(self.cstr(cpu.x[0]).strip()))
            except ValueError:
                self._fret(cpu, 0.0)

        def strto(cpu, base_index, unsigned, bits=64):
            text = self.cstr(cpu.x[0]).strip()
            base = _signed32(cpu.x[base_index]) if base_index else 10
            try:
                value = int(text, base if base else 0)
            except ValueError:
                value = 0
            if cpu.x[1]:
                self.mem.write_int(cpu.x[1], cpu.x[0] + len(text), 8)
            cpu.set_ret(value & ((1 << bits) - 1))

        S["_strtol"] = lambda cpu: strto(cpu, 2, False)
        S["_strtoll"] = lambda cpu: strto(cpu, 2, False)
        S["_strtoul"] = lambda cpu: strto(cpu, 2, True)
        S["_strtoull"] = lambda cpu: strto(cpu, 2, True)

        @stub("_strtod")
        def _strtod(cpu):
            try:
                self._fret(cpu, float(self.cstr(cpu.x[0]).strip()))
            except ValueError:
                self._fret(cpu, 0.0)

        @stub("_strtof")
        def _strtof(cpu):
            try:
                self._fret(cpu, float(self.cstr(cpu.x[0]).strip()),
                           single=True)
            except ValueError:
                self._fret(cpu, 0.0, single=True)

        @stub("_qsort")
        def _qsort(cpu):
            base, count, size, cmp_fn = cpu.x[0], cpu.x[1], cpu.x[2], cpu.x[3]
            items = [self.mem.read(base + i * size, size)
                     for i in range(count)]
            addrs = {}
            for item in items:
                addrs.setdefault(item, self.alloc_bytes(item))

            def key_cmp(a, b):
                result = self.call_guest(cmp_fn, [addrs[a], addrs[b]])
                return _signed32(result)
            from functools import cmp_to_key
            items.sort(key=cmp_to_key(key_cmp))
            for i, item in enumerate(items):
                self.mem.write(base + i * size, item)
            cpu.set_ret(0)

        @stub("_bsearch")
        def _bsearch(cpu):
            key, base, count, size, cmp_fn = \
                cpu.x[0], cpu.x[1], cpu.x[2], cpu.x[3], cpu.x[4]
            for i in range(count):
                result = self.call_guest(
                    cmp_fn, [key, base + i * size])
                if _signed32(result) == 0:
                    cpu.set_ret(base + i * size)
                    return
            cpu.set_ret(0)

        @stub("_rand _random")
        def _rand(cpu):
            self._rand_state = (self._rand_state * 1103515245 + 12345) \
                & 0x7FFFFFFF
            cpu.set_ret(self._rand_state)

        @stub("_srand _srandom")
        def _srand(cpu):
            self._rand_state = cpu.x[0] & 0x7FFFFFFF or 1
            cpu.set_ret(0)

        @stub("_arc4random")
        def _arc4random(cpu):
            self._rand_state = (self._rand_state * 6364136223846793005
                                + 1442695040888963407) & MASK64
            cpu.set_ret((self._rand_state >> 32) & 0xFFFFFFFF)

        @stub("_getenv")
        def _getenv(cpu):
            cpu.set_ret(0)

        @stub("_setenv _unsetenv")
        def _setenv(cpu):
            cpu.set_ret(0)

        @stub("_getpid")
        def _getpid(cpu):
            cpu.set_ret(4242)

        @stub("_mach_absolute_time")
        def _mach_time(cpu):
            cpu.set_ret(int((time.time() - self._start) * 1e9))

        @stub("_clock_gettime")
        def _clock_gettime(cpu):
            now = time.time()
            if cpu.x[1]:
                self.mem.write_int(cpu.x[1], int(now), 8)
                self.mem.write_int(cpu.x[1] + 8,
                                   int((now % 1) * 1e9), 8)
            cpu.set_ret(0)

        @stub("_gettimeofday")
        def _gettimeofday(cpu):
            now = time.time()
            if cpu.x[0]:
                self.mem.write_int(cpu.x[0], int(now), 8)
                self.mem.write_int(cpu.x[0] + 8,
                                   int((now % 1) * 1e6), 4)
            cpu.set_ret(0)

        @stub("_time")
        def _time(cpu):
            now = int(time.time())
            if cpu.x[0]:
                self.mem.write_int(cpu.x[0], now, 8)
            cpu.set_ret(now)

        S["_sleep"] = ret_const(0)
        S["_usleep"] = ret_const(0)
        S["_nanosleep"] = ret_const(0)
        S["_sysctlbyname"] = ret_const(-1)
        S["_isatty"] = ret_const(0)

        # TLS bootstrap ---------------------------------------------------
        @stub("__tlv_bootstrap")
        def _tlv_bootstrap(cpu):
            descriptor = cpu.x[0]
            offset = self.mem.read_int(descriptor + 16, 8)
            state = self._threads[self._current_thread]
            cpu.set_ret(state["tls"] + offset)

        # pthread / dispatch ------------------------------------------------
        @stub("_pthread_self")
        def _pthread_self(cpu):
            cpu.set_ret(self._threads[self._current_thread]["tpidr"])

        @stub("_pthread_key_create")
        def _pthread_key_create(cpu):
            key = self._pthread_key_next
            self._pthread_key_next += 1
            self._pthread_keys[key] = cpu.x[1]     # destructor
            if cpu.x[0]:
                self.mem.write_int(cpu.x[0], key, 8)
            cpu.set_ret(0)

        @stub("_pthread_setspecific")
        def _pthread_setspecific(cpu):
            state = self._threads[self._current_thread]
            state["specifics"][cpu.x[0]] = cpu.x[1]
            cpu.set_ret(0)

        @stub("_pthread_getspecific")
        def _pthread_getspecific(cpu):
            state = self._threads[self._current_thread]
            cpu.set_ret(state["specifics"].get(cpu.x[0], 0))

        S["_pthread_mutex_lock"] = ret_const(0)
        S["_pthread_mutex_unlock"] = ret_const(0)
        S["_pthread_mutex_trylock"] = ret_const(0)
        S["_pthread_mutex_init"] = ret_const(0)
        S["_pthread_mutex_destroy"] = ret_const(0)
        S["_pthread_rwlock_rdlock"] = ret_const(0)
        S["_pthread_rwlock_wrlock"] = ret_const(0)
        S["_pthread_rwlock_unlock"] = ret_const(0)
        S["_pthread_cond_wait"] = ret_const(0)
        S["_pthread_cond_signal"] = ret_const(0)
        S["_pthread_cond_broadcast"] = ret_const(0)

        @stub("_pthread_once")
        def _pthread_once(cpu):
            token = self.mem.read_int(cpu.x[0], 8) if cpu.x[0] else 1
            if token == 0:
                self.mem.write_int(cpu.x[0], 1, 8)
                self.call_guest(cpu.x[1], [])
            cpu.set_ret(0)

        @stub("_dispatch_once")
        def _dispatch_once(cpu):
            token = self.mem.read_int(cpu.x[0], 8) if cpu.x[0] else 1
            if token == 0:
                self.mem.write_int(cpu.x[0], -1, 8)
                self.call_guest(cpu.x[1], [])
            cpu.set_ret(0)

        @stub("_dispatch_once_f")
        def _dispatch_once_f(cpu):
            token = self.mem.read_int(cpu.x[0], 8) if cpu.x[0] else 1
            if token == 0:
                self.mem.write_int(cpu.x[0], -1, 8)
                self.call_guest(cpu.x[2], [cpu.x[1]])
            cpu.set_ret(0)

        @stub("_pthread_create")
        def _pthread_create(cpu):
            # Single-threaded interpreter: run the start routine
            # synchronously on a fresh TLS view, recorded honestly.
            self.threads_run_synchronously += 1
            previous = self._current_thread
            tid = max(self._threads) + 1
            self._switch_thread_state(tid)
            try:
                self.call_guest(cpu.x[2], [cpu.x[3]])
            finally:
                self._switch_thread_state(previous)
            if cpu.x[0]:
                self.mem.write_int(cpu.x[0], tid, 8)
            cpu.set_ret(0)

        S["_pthread_join"] = ret_const(0)
        S["_pthread_detach"] = ret_const(0)
        S["_sched_yield"] = ret_const(0)

        @stub("_dispatch_get_global_queue _dispatch_queue_create")
        def _dispatch_queue(cpu):
            cpu.set_ret(self.alloc(64))

        @stub("_dispatch_async _dispatch_sync")
        def _dispatch_async(cpu):
            # block layout: isa, flags, reserved, invoke, descriptor
            block = cpu.x[1]
            invoke = self.mem.read_int(block + 16, 8) if block else 0
            if invoke:
                self.call_guest(invoke, [block])
            cpu.set_ret(0)

        # dyld ------------------------------------------------------------
        S["_dyld_image_count"] = ret_const(1)

        @stub("_dyld_get_image_name")
        def _dyld_image_name(cpu):
            cpu.set_ret(self.alloc_cstr(
                self.image.id_dylib if self.image else "plugin"))

        @stub("_dyld_get_image_header")
        def _dyld_image_header(cpu):
            cpu.set_ret(self.load_base)

        @stub("_dyld_get_image_vmaddr_slide")
        def _dyld_slide(cpu):
            cpu.set_ret(self.slide)

        @stub("_dlopen")
        def _dlopen(cpu):
            cpu.set_ret(self.load_base or 1)

        @stub("_dlsym")
        def _dlsym(cpu):
            name = self.cstr(cpu.x[1])
            addr = self.resolve_export(name)
            cpu.set_ret(addr or 0)

        # lazy binds are applied eagerly at load, so the stub binder
        # is never needed for resolution
        S["dyld_stub_binder"] = ret_const(0)
        S["_dlclose"] = ret_const(0)
        S["_dlerror"] = ret_const(0)

        # C++ runtime basics ----------------------------------------------
        @stub("_Znwm _Znam __Znwm _ZnwmRKSt9nothrow_t")
        def _operator_new(cpu):
            cpu.set_ret(self.alloc(cpu.x[0]))

        @stub("_ZdlPv _ZdaPv _ZdlPvm _ZdaPvm")
        def _operator_delete(cpu):
            self.free(cpu.x[0])
            cpu.set_ret(0)

        @stub("__cxa_guard_acquire")
        def _guard_acquire(cpu):
            guard = cpu.x[0]
            if self.mem.read(guard, 1)[0]:
                cpu.set_ret(0)
            else:
                self.mem.write(guard, b"\x01")
                cpu.set_ret(1)

        S["__cxa_guard_release"] = ret_const(0)
        S["__cxa_guard_abort"] = ret_const(0)

        @stub("__cxa_atexit")
        def _cxa_atexit(cpu):
            self._atexit.append((cpu.x[0], cpu.x[1]))
            cpu.set_ret(0)

        @stub("__cxa_throw")
        def _cxa_throw(cpu):
            raise GuestExit(6, "cxa_throw (guest C++ exception, "
                               "unwinding not modelled)")

        S["__cxa_begin_catch"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["__cxa_end_catch"] = ret_const(0)
        S["__gxx_personality_v0"] = ret_const(0)
        S["_ZSt9terminatev"] = _abort
        S["__dynamic_cast"] = ret_const(0)

        # ObjC (implemented below) -----------------------------------------
        S["_objc_msgSend"] = lambda cpu: self._objc_msg_send(cpu)
        S["_objc_msgSendSuper"] = \
            lambda cpu: self._objc_msg_send(cpu, super_call=True)
        S["_objc_msgSend_stret"] = lambda cpu: self._objc_msg_send(cpu)
        S["_objc_msgSendSuper_stret"] = \
            lambda cpu: self._objc_msg_send(cpu, super_call=True)
        S["_objc_alloc_init"] = lambda cpu: self._objc_alloc_init(cpu)
        S["_objc_getClass"] = lambda cpu: self._objc_get_class(cpu)
        S["_objc_lookUpClass"] = lambda cpu: self._objc_get_class(cpu)
        S["_objc_getMetaClass"] = \
            lambda cpu: self._objc_get_class(cpu, metaclass=True)
        S["_sel_registerName"] = lambda cpu: cpu.set_ret(
            self._selector(self.cstr(cpu.x[0])))
        S["_sel_getName"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_retain"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_release"] = ret_const(0)
        S["_objc_autorelease"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_retainAutoreleasedReturnValue"] = \
            lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_storeStrong"] = lambda cpu: (
            self.mem.write_int(cpu.x[0], cpu.x[1], 8), cpu.set_ret(0))
        S["_objc_loadWeakRetained"] = lambda cpu: cpu.set_ret(
            self.mem.read_int(cpu.x[0], 8) if cpu.x[0] else 0)
        S["_objc_storeWeak"] = lambda cpu: (
            self.mem.write_int(cpu.x[0], cpu.x[1], 8),
            cpu.set_ret(cpu.x[1]))
        S["_objc_destroyWeak"] = ret_const(0)
        S["_object_getClass"] = lambda cpu: cpu.set_ret(
            self.mem.read_int(cpu.x[0], 8) if cpu.x[0] else 0)
        S["_class_getName"] = lambda cpu: self._class_get_name(cpu)
        S["_class_getSuperclass"] = \
            lambda cpu: self._class_get_superclass(cpu)
        S["_objc_alloc"] = lambda cpu: self._objc_alloc(cpu)
        S["_objc_opt_new"] = lambda cpu: self._objc_alloc_init(cpu)
        S["_objc_opt_class"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_opt_self"] = lambda cpu: cpu.set_ret(cpu.x[0])
        S["_objc_opt_isKindOfClass"] = \
            lambda cpu: self._objc_is_kind_of(cpu)
        S["_objc_opt_respondsToSelector"] = \
            lambda cpu: self._objc_responds(cpu)
        return S

    # ------------------------------------------------------------- ObjC
    def _selector(self, name):
        if name not in self._selectors:
            self._selectors[name] = self.alloc_cstr(name)
        return self._selectors[name]

    def _selector_name(self, sel):
        if not sel:
            return ""
        for name, addr in self._selectors.items():
            if addr == sel:
                return name
        return self.cstr(sel)

    def _objc_external_class(self, name, metaclass=False):
        record = self.objc_classes.get(name)
        if record is None:
            record = self._make_external_class(name)
        return record["meta_addr"] if metaclass else record["addr"]

    def _make_external_class(self, name):
        # class + metaclass objects with class_ro_t so guest code
        # reading name/superclass sees coherent data.  NSObject is
        # the root; other externals subclass NSObject in this model.
        addr = self.alloc(40)
        meta_addr = self.alloc(40)
        name_addr = self.alloc_cstr(name)
        ro = self.alloc(72)
        meta_ro = self.alloc(72)
        self.mem.write_int(ro + 8, 8, 4)        # instanceSize
        self.mem.write_int(ro + 24, name_addr, 8)
        self.mem.write_int(meta_ro + 8, 40, 4)
        self.mem.write_int(meta_ro + 24, name_addr, 8)
        empty_cache = self._resolve_import("__objc_empty_cache")
        record = {"name": name, "addr": addr, "meta_addr": meta_addr,
                  "super_addr": 0, "meta_super_addr": 0,
                  "instance_size": 8, "methods": {}, "class_methods": {},
                  "external": True, "ivars": []}
        if name != "NSObject":
            root = self.objc_classes.get("NSObject") or \
                self._make_external_class("NSObject")
            record["super_addr"] = root["addr"]
            record["meta_super_addr"] = root["meta_addr"]
        self.mem.write_int(addr, meta_addr, 8)
        self.mem.write_int(addr + 8, record["super_addr"], 8)
        self.mem.write_int(addr + 16, empty_cache, 8)
        self.mem.write_int(addr + 32, ro, 8)
        self.mem.write_int(meta_addr, meta_addr, 8)
        self.mem.write_int(meta_addr + 8, record["meta_super_addr"], 8)
        self.mem.write_int(meta_addr + 16, empty_cache, 8)
        self.mem.write_int(meta_addr + 32, meta_ro, 8)
        self.objc_classes[name] = record
        self._objc_class_by_addr[addr] = record
        self._objc_meta_by_addr[meta_addr] = record
        return record

    def _parse_method_list(self, list_addr):
        methods = {}
        if not list_addr:
            return methods
        entsize_flags = self.mem.read_int(list_addr, 4)
        count = self.mem.read_int(list_addr + 4, 4)
        relative = bool(entsize_flags & 0x80000000)
        entsize = entsize_flags & 0xFFFF
        if count > 10000 or entsize == 0:
            return methods
        for i in range(count):
            entry = list_addr + 8 + i * entsize
            if relative:
                # name offset -> selector-reference slot; the slot
                # holds a pointer to the method-name string
                name_off = _signed32(self.mem.read_int(entry, 4))
                selref = entry + name_off
                name_ptr = self.mem.read_int(selref, 8)
                name = self.cstr(name_ptr)
                imp_off = _signed32(self.mem.read_int(entry + 8, 4))
                imp = entry + 8 + imp_off
            else:
                name_ptr = self.mem.read_int(entry, 8)
                name = self.cstr(name_ptr)
                imp = self.mem.read_int(entry + 16, 8)
            if name and imp:
                methods[name] = imp
        return methods

    def _read_class_ro(self, class_addr):
        data = self.mem.read_int(class_addr + 32, 8) & ~7
        if not data:
            return None
        return {
            "instance_size": self.mem.read_int(data + 8, 4),
            "name": self.cstr(self.mem.read_int(data + 24, 8)),
            "base_methods": self.mem.read_int(data + 32, 8),
            "ivars": self.mem.read_int(data + 48, 8),
        }

    def _register_objc(self, img):
        # intern selectors first so selref slots hold canonical SELs
        selrefs = img.section("__DATA", "__objc_selrefs")
        if selrefs:
            for i in range(selrefs.size // 8):
                slot = selrefs.addr + self.slide + i * 8
                name = self.cstr(self.mem.read_int(slot, 8))
                if name:
                    self.mem.write_int(slot, self._selector(name), 8)
        registered = []
        classlist = img.section("__DATA_CONST", "__objc_classlist") or \
            img.section("__DATA", "__objc_classlist")
        if not classlist:
            return registered
        for i in range(classlist.size // 8):
            addr = self.mem.read_int(
                classlist.addr + self.slide + i * 8, 8)
            if not addr:
                continue
            meta_addr = self.mem.read_int(addr, 8)
            super_addr = self.mem.read_int(addr + 8, 8)
            ro = self._read_class_ro(addr)
            meta_ro = self._read_class_ro(meta_addr) if meta_addr else None
            if not ro or not ro["name"]:
                continue
            record = {
                "name": ro["name"], "addr": addr,
                "meta_addr": meta_addr, "super_addr": super_addr,
                "meta_super_addr": self.mem.read_int(meta_addr + 8, 8)
                if meta_addr else 0,
                "instance_size": ro["instance_size"] or 8,
                "methods": self._parse_method_list(ro["base_methods"]),
                "class_methods": self._parse_method_list(
                    meta_ro["base_methods"]) if meta_ro else {},
                "external": False, "ivars": [],
            }
            self.objc_classes[record["name"]] = record
            self._objc_class_by_addr[addr] = record
            if meta_addr:
                self._objc_meta_by_addr[meta_addr] = record
            registered.append(record["name"])
        return registered

    def _class_record_for_receiver(self, receiver):
        """(record, is_class_receiver) for dispatch."""
        if receiver in self._objc_class_by_addr:
            return self._objc_class_by_addr[receiver], True
        if receiver in self._objc_meta_by_addr:
            return self._objc_meta_by_addr[receiver], True
        isa = self.mem.read_int(receiver, 8)
        if isa in self._objc_class_by_addr:
            return self._objc_class_by_addr[isa], False
        return None, False

    def _lookup_imp(self, record, selector, class_method):
        current = record
        seen = set()
        while current and id(current) not in seen:
            seen.add(id(current))
            table = current["class_methods"] if class_method \
                else current["methods"]
            if selector in table:
                return table[selector], current
            super_addr = current["meta_super_addr"] if class_method \
                else current["super_addr"]
            if not super_addr:
                break
            current = self._objc_class_by_addr.get(super_addr) or \
                self._objc_meta_by_addr.get(super_addr)
        return 0, None

    def _objc_alloc_instance(self, record):
        size = max(record["instance_size"], 8)
        instance = self.alloc(size)
        self.mem.write_int(instance, record["addr"], 8)
        return instance

    def _objc_alloc(self, cpu):
        record = self._objc_class_by_addr.get(cpu.x[0])
        cpu.set_ret(self._objc_alloc_instance(record) if record else 0)

    def _objc_alloc_init(self, cpu):
        record = self._objc_class_by_addr.get(cpu.x[0])
        if not record:
            cpu.set_ret(0)
            return
        instance = self._objc_alloc_instance(record)
        cpu.set_ret(self._objc_dispatch(
            instance, self._selector("init"), cpu, first_arg=2))

    def _objc_get_class(self, cpu, metaclass=False):
        name = self.cstr(cpu.x[0])
        record = self.objc_classes.get(name)
        if record is None:
            record = self._make_external_class(name)
        cpu.set_ret(record["meta_addr"] if metaclass else record["addr"])

    def _class_get_name(self, cpu):
        record = self._objc_class_by_addr.get(cpu.x[0]) or \
            self._objc_meta_by_addr.get(cpu.x[0])
        cpu.set_ret(self.alloc_cstr(record["name"]) if record else 0)

    def _class_get_superclass(self, cpu):
        record = self._objc_class_by_addr.get(cpu.x[0])
        cpu.set_ret(record["super_addr"] if record else 0)

    def _objc_responds(self, cpu):
        record, is_class = self._class_record_for_receiver(cpu.x[0])
        if not record:
            cpu.set_ret(0)
            return
        imp, _ = self._lookup_imp(
            record, self._selector_name(cpu.x[1]), is_class)
        cpu.set_ret(1 if imp else 0)

    def _objc_is_kind_of(self, cpu):
        record, _ = self._class_record_for_receiver(cpu.x[0])
        target = self._objc_class_by_addr.get(cpu.x[1])
        while record and target:
            if record is target:
                cpu.set_ret(1)
                return
            record = self._objc_class_by_addr.get(record["super_addr"])
        cpu.set_ret(0)

    def _objc_msg_send(self, cpu, super_call=False):
        if super_call:
            # objc_super {receiver, super_class}
            receiver = self.mem.read_int(cpu.x[0], 8)
            super_addr = self.mem.read_int(cpu.x[0] + 8, 8)
            selector = cpu.x[1]
            result = self._objc_dispatch(
                receiver, selector, cpu, first_arg=2,
                start_class_addr=super_addr)
            cpu.set_ret(result)
            return
        receiver, selector = cpu.x[0], cpu.x[1]
        if not receiver:
            cpu.set_ret(0)
            cpu.set_d(0, 0.0)
            return
        result = self._objc_dispatch(receiver, selector, cpu, first_arg=2)
        cpu.set_ret(result)

    def _objc_dispatch(self, receiver, selector, cpu, first_arg=2,
                       start_class_addr=None):
        name = self._selector_name(selector)
        record, is_class = self._class_record_for_receiver(receiver)
        if start_class_addr:
            start = self._objc_class_by_addr.get(start_class_addr) or \
                self._objc_meta_by_addr.get(start_class_addr)
            if start:
                record = start
        if record is None:
            self.missing_objc_methods.append(
                f"[? {name}] (unknown receiver {receiver:#x})")
            return 0
        imp, _owner = self._lookup_imp(record, name, is_class)
        if imp:
            # preserve argument registers x2..x7, x8 (stret), FP args
            args = [receiver, selector] + \
                [cpu.x[i] for i in range(first_arg, 8)]
            saved_x8 = cpu.x[8]
            saved_q = list(cpu.q)
            try:
                result = self.call_guest(imp, args)
            finally:
                cpu.x[8] = saved_x8
            # restore FP return (call_guest restores saved q regs)
            cpu.q[0] = self._q_from_double(self.last_fp_return)
            return result
        return self._objc_root_method(record, is_class, receiver,
                                      name, cpu)

    @staticmethod
    def _q_from_double(value):
        return struct.unpack("<Q", struct.pack("<d", value))[0]

    def _objc_root_method(self, record, is_class, receiver, name, cpu):
        """NSObject root-class behaviour for methods no guest class
        implements.  Unknown methods are recorded and return 0."""
        if name == "alloc" and is_class:
            return self._objc_alloc_instance(record)
        if name in ("init", "self"):
            return receiver
        if name == "new" and is_class:
            instance = self._objc_alloc_instance(record)
            return self._objc_dispatch(
                instance, self._selector("init"), cpu)
        if name == "class":
            return record["meta_addr"] if is_class else record["addr"]
        if name == "superclass":
            return record["super_addr"]
        if name in ("retain", "autorelease", "copy", "mutableCopy"):
            return receiver
        if name in ("release", "dealloc"):
            return 0
        if name == "retainCount":
            return 1
        if name == "hash":
            return receiver & 0xFFFFFFFF
        if name == "isEqual:":
            return 1 if cpu.x[2] == receiver else 0
        if name == "respondsToSelector:":
            imp, _ = self._lookup_imp(
                record, self._selector_name(cpu.x[2]), is_class)
            return 1 if imp else 0
        if name == "isKindOfClass:":
            target = self._objc_class_by_addr.get(cpu.x[2])
            current = record
            while current and target:
                if current is target:
                    return 1
                current = self._objc_class_by_addr.get(
                    current["super_addr"])
            return 0
        if name == "isMemberOfClass:":
            target = self._objc_class_by_addr.get(cpu.x[2])
            return 1 if target is record else 0
        if name == "description":
            return self.alloc_cstr(f"<{record['name']}: {receiver:#x}>")
        if name == "performSelector:":
            return self._objc_dispatch(receiver, cpu.x[2], cpu)
        if name == "performSelector:withObject:":
            saved = cpu.x[2]
            cpu.x[2] = cpu.x[3]
            try:
                return self._objc_dispatch(receiver, saved, cpu)
            finally:
                cpu.x[2] = saved
        self.missing_objc_methods.append(
            f"{'+' if is_class else '-'}[{record['name']} {name}]")
        return 0
