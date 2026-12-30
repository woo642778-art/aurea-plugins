"""PE guest runtime: load a .aex/.dll into the x86-64 interpreter,
resolve imports to host trampolines (WinAPI/CRT shims), call guest
functions with the Win64 calling convention.

Interpreter-only by design: guest bytes are data, never host code, so
no executable pages / JIT are needed (iOS W^X).  Unknown imports get a
recording stub that returns 0 and is listed in ``missing_imports`` --
the list, not a guess, is the distance metric for a given binary.
"""
from __future__ import annotations

import math
import struct
import time

import pe_loader
import seh
from x86_min import GuestMemoryError, Trap, X86Min

HEAP_BASE = 0x00007F0000000000
TRAMP_BASE = 0x00007F1000000000
STACK_BASE = 0x00007F2000000000
STACK_SIZE = 0x1000000
HALT_ADDR = 0x00007F3000000000
TEB_ADDR = 0x00007F4000000000


def _signed(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >> 31 else v


class GuestExit(Exception):
    def __init__(self, code, why="exit"):
        super().__init__(f"guest {why}({code})")
        self.code = code


class PERuntime:
    def __init__(self, strict_imports=False):
        self.cpu = X86Min()
        self.mem = self.cpu
        self.strict_imports = strict_imports
        self.missing_imports = []
        self.import_calls = []
        self.debug_output = []
        self.exports = {}
        self.pe = None
        self.load_base = 0
        self._heap_next = HEAP_BASE
        self._free_list = {}          # size -> [addr]
        self._alloc_sizes = {}
        self._tramp_next = TRAMP_BASE
        self._tramp_cache = {}
        self._depth = 0
        self._last_error = 0
        self._tls = {}
        self._tls_next = 0
        self._atexit = []
        self._rand_state = 1
        self._qpc = 0
        self._start = time.time()
        # SEH / C++ exception dispatch state (see seh.py)
        self.dispatcher = seh.ExceptionDispatcher(self)
        self._dispatch_current = None
        self._cxx_exception_stack = []
        self._active_establishers = []
        self._cxx_resume_addr = 0
        self._unhandled_filter = 0
        self._call_stack = []
        self._data_cells = {}
        self._init_thread_state = {}
        self._tls_template_block = 0
        self._entry_rva = 0
        self._setup_teb()
        self._stubs = self._build_stubs()

    @property
    def missing_handlers(self):
        return self.dispatcher.missing_handlers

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
            self.cpu.map_region(addr, bytes(rounded))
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
            # Re-registration replaces the implementation at the
            # same trampoline address (register_import after load
            # depends on this; first-wins would silently keep the
            # missing-import stub).
            addr = self._tramp_cache[name]
            self.cpu.register_host(addr, fn)
            return addr
        addr = self._tramp_next
        self._tramp_next += 0x10
        self.cpu.map_region(addr, b"\xc3" + bytes(15))
        self.cpu.register_host(addr, fn)
        self._tramp_cache[name] = addr
        return addr

    def _setup_teb(self):
        self.cpu.map_region(TEB_ADDR, bytes(0x2000))
        tls_slots = TEB_ADDR + 0x1000
        # TEB: StackBase 0x08, StackLimit 0x10, Self 0x30,
        # ThreadLocalStoragePointer 0x58
        for off, val in ((0x08, STACK_BASE + STACK_SIZE),
                         (0x10, STACK_BASE), (0x30, TEB_ADDR),
                         (0x58, tls_slots)):
            self.mem.write(TEB_ADDR + off, struct.pack("<Q", val))
        for attr in ("fs_base", "gs_base"):
            if hasattr(self.cpu, attr):
                setattr(self.cpu, attr, TEB_ADDR)
        self._tls_slots = tls_slots
        self.cpu.map_region(STACK_BASE, bytes(STACK_SIZE))
        self.cpu.map_region(HALT_ADDR, b"\xc3" + bytes(15))

    # ------------------------------------------------------------ load
    def load_pe(self, data: bytes, load_base=None, run_entry=True,
                crt_startup="auto"):
        """crt_startup: "auto" runs the runtime CRT-startup equivalent
        (.CRT initializers) only when the image has no entry point --
        a guest _DllMainCRTStartup (dynamic CRT via _initterm import,
        or static CRT) drives its own initializers and must not be
        double-run.  "runtime" forces the runtime path, "guest"/"none"
        never run .CRT from the runtime."""
        pe = pe_loader.parse_pe(data)
        self.pe = pe
        self._entry_rva = pe.entry_rva
        self.load_base = pe.image_base if load_base is None else load_base
        image, applied = pe.map_image(self.load_base)
        self.cpu.map_region(self.load_base, bytes(image))
        self.exports = {name: self.load_base + rva
                        for name, rva in pe.exports}
        for imp in pe.imports:
            stub = self._import_stub(imp.dll, imp.name, imp.ordinal)
            self.mem.write(self.load_base + imp.iat_rva,
                           struct.pack("<Q", stub))
        self._load_delay_imports(pe)
        self._init_security_cookie(pe)
        exception_entries = self.dispatcher.load_pdata(pe, self.load_base)
        tls_index = self._setup_tls(pe)
        report = {
            "machine": hex(pe.machine), "is_64": pe.is_64,
            "load_base": hex(self.load_base),
            "entry": hex(self.load_base + pe.entry_rva),
            "exports": sorted(self.exports),
            "imports": len(pe.imports),
            "import_dlls": sorted({i.dll for i in pe.imports}),
            "relocations_applied": applied,
            "missing_imports": list(self.missing_imports),
            "missing_handlers": list(self.missing_handlers),
            "tls_callbacks": 0, "exception_entries": exception_entries,
            "tls_index": tls_index,
            "static_initializers_run": 0,
        }
        callbacks = self._tls_callbacks(pe)
        report["tls_callbacks"] = len(callbacks)
        if run_entry:
            for cb in callbacks:
                self.call_guest(cb, [self.load_base, 1, 0])
            run_crt = crt_startup == "runtime" or (
                crt_startup == "auto" and not pe.entry_rva)
            if run_crt:
                report["static_initializers_run"] = \
                    self._run_crt_initializers(pe)
            if pe.entry_rva:
                self.call_guest(self.load_base + pe.entry_rva,
                                [self.load_base, 1, 0])   # DllMain attach
        return report

    def _setup_tls(self, pe):
        """Allocate a TLS index, copy the TLS template into a block,
        publish it in the TEB TLS slots and the _tls_index cell."""
        rva, _size = pe.directories[pe_loader.DIR_TLS]
        if not rva or not pe.is_64:
            return None
        try:
            raw = pe.read_at_rva(rva, 40)
        except Exception:
            return None
        start_va, end_va, index_va, _callbacks, zero_fill = \
            struct.unpack_from("<QQQQI", raw, 0)
        index = self._tls_next
        self._tls_next += 1
        start = start_va - pe.image_base + self.load_base
        size = max(end_va - start_va, 0) + zero_fill
        block = self.alloc(max(size, 8), 16)
        if end_va > start_va:
            self.mem.write(block, self.mem.read(start, end_va - start_va))
        self._tls_template_block = block
        if index < 64:
            self.mem.write(self._tls_slots + 8 * index,
                           struct.pack("<Q", block))
        self._tls[index] = block
        if index_va:
            addr = index_va - pe.image_base + self.load_base
            try:
                self.mem.write(addr, struct.pack("<I", index))
            except Exception:
                pass
        cell = self._data_cells.get("_tls_index")
        if cell:
            self.mem.write(cell, struct.pack("<I", index))
        return index

    def _crt_initializers(self, pe):
        """Function pointers in the merged .CRT section (the linker
        merges .CRT$XI/XC/XT/XL; order is preserved, boundaries are
        not, so nulls are skipped and every in-image executable
        pointer is treated as an initializer)."""
        out = []
        exec_ranges = [(self.load_base + s.virtual_address,
                        self.load_base + s.virtual_address
                        + max(s.virtual_size, s.size_of_raw_data))
                       for s in pe.sections if s.executable]
        for s in pe.sections:
            if not s.name.startswith(".CRT"):
                continue
            addr = self.load_base + s.virtual_address
            size = max(s.virtual_size, s.size_of_raw_data)
            for off in range(0, size - 7, 8):
                ptr = struct.unpack(
                    "<Q", self.mem.read(addr + off, 8))[0]
                if ptr and any(lo <= ptr < hi for lo, hi in exec_ranges):
                    out.append(ptr)
        return out

    def _run_crt_initializers(self, pe):
        count = 0
        for fn in self._crt_initializers(pe):
            self.call_guest(fn, [])
            count += 1
        return count

    def unload_pe(self):
        """DllMain detach (guest CRT startup runs its terminators),
        then atexit/_onexit functions registered through imports, in
        reverse registration order."""
        report = {"detach_called": False, "atexit_run": 0}
        if self._entry_rva:
            self.call_guest(self.load_base + self._entry_rva,
                            [self.load_base, 0, 0])   # DLL_PROCESS_DETACH
            report["detach_called"] = True
        report["atexit_run"] = len(self._atexit)
        self.run_atexit()
        return report

    def _load_delay_imports(self, pe):
        rva, _size = pe.directories[pe_loader.DIR_DELAY]
        if not rva:
            return
        desc = rva
        while True:
            attrs, name_rva, _hmod, iat_rva, int_rva = struct.unpack_from(
                "<IIIII", pe._raw, pe.rva_to_offset(desc))
            if name_rva == 0 and iat_rva == 0:
                break
            dll = pe.cstr_at_rva(name_rva)
            # RVA-based descriptors have attrs bit0 set; VA-based need
            # image_base subtracted
            base = 0 if attrs & 1 else pe.image_base
            i = 0
            while True:
                val = struct.unpack_from(
                    "<Q", pe._raw,
                    pe.rva_to_offset(int_rva - base + i * 8))[0]
                if val == 0:
                    break
                if val & (1 << 63):
                    name, ordinal = None, val & 0xFFFF
                else:
                    name = pe.cstr_at_rva(val - base + 2)
                    ordinal = None
                stub = self._import_stub(dll, name, ordinal)
                self.mem.write(self.load_base + (iat_rva - base) + i * 8,
                               struct.pack("<Q", stub))
                i += 1
            desc += 32

    def _init_security_cookie(self, pe):
        rva, _size = pe.directories[pe_loader.DIR_LOADCFG]
        if not rva:
            return
        try:
            raw = pe.read_at_rva(rva, 144)
        except Exception:
            return
        if len(raw) < 96:
            return
        cookie_ptr = struct.unpack_from("<Q", raw, 88)[0]
        if cookie_ptr:
            # cookie_ptr is a VA at preferred base; relocate it
            addr = cookie_ptr - pe.image_base + self.load_base
            cur = struct.unpack("<Q", self.mem.read(addr, 8))[0]
            if cur in (0, 0x2B992DDFA232):
                self.mem.write(addr, struct.pack(
                    "<Q", (0x9E3779B97F4A7C15 ^ self.load_base) & 0x0000FFFFFFFFFFFF))

    def _tls_callbacks(self, pe):
        rva, _size = pe.directories[pe_loader.DIR_TLS]
        if not rva or not pe.is_64:
            return []
        try:
            raw = pe.read_at_rva(rva, 40)
        except Exception:
            return []
        _start, _end, _index, callbacks_va = struct.unpack_from(
            "<QQQQ", raw, 0)
        if not callbacks_va:
            return []
        addr = callbacks_va - pe.image_base + self.load_base
        out = []
        for i in range(64):
            cb = struct.unpack("<Q", self.mem.read(addr + 8 * i, 8))[0]
            if not cb:
                break
            out.append(cb - pe.image_base + self.load_base
                       if cb >= pe.image_base else cb)
        return out

    def resolve_export(self, name):
        if name in self.exports:
            return self.exports[name]
        for k, v in self.exports.items():     # decorated variants
            if k.lstrip("_").split("@")[0] == name:
                return v
        return None

    # -------------------------------------------------------- call guest
    def _snapshot_context(self, rip=None):
        cpu = self.cpu
        return {"regs": dict(cpu.reg),
                "rip": cpu.rip if rip is None else rip,
                "rsp": cpu.reg["rsp"],
                "xmm": list(cpu.xmm)}

    def _trap_signal(self, exc):
        cpu = self.cpu
        if isinstance(exc, GuestMemoryError):
            kind = 1 if exc.perm == "w" else 0
            return seh.GuestExceptionSignal(
                seh.EXCEPTION_ACCESS_VIOLATION, 0, cpu.rip,
                [kind, exc.va], self._snapshot_context())
        codes = {"int3": seh.EXCEPTION_BREAKPOINT,
                 "ud2": seh.EXCEPTION_ILLEGAL_INSTRUCTION,
                 "ud0/ud1": seh.EXCEPTION_ILLEGAL_INSTRUCTION,
                 "divide-error": seh.EXCEPTION_INT_DIVIDE_BY_ZERO,
                 "int1": 0x80000004}
        code = codes.get(exc.kind, seh.EXCEPTION_ILLEGAL_INSTRUCTION)
        return seh.GuestExceptionSignal(
            code, 0, exc.rip, [], self._snapshot_context(rip=exc.rip))

    def _dispatch(self, signal, level, continuation):
        """Run search (+unwind) for one call_guest segment.  Returns
        an ExecuteHandlerSignal / continue tuple, or None when this
        segment has no handler (signal keeps its search state so the
        caller level can continue with the next segment)."""
        # vectored exception handlers run before any frame handler,
        # once per exception (innermost segment first)
        vec = self.dispatcher.run_vectored_handlers(signal, level)
        if vec is not None:
            return vec
        self.dispatcher.build_frames(signal, signal.context, level,
                                     HALT_ADDR)
        signal.context = continuation
        result = self.dispatcher.dispatch_search(signal)
        if result is None:
            return None
        if isinstance(result, tuple):       # continue execution
            return result
        self.dispatcher.unwind_to_target(signal, result)
        if not result.target_rip and self._cxx_resume_addr:
            result.target_rip = self._cxx_resume_addr
            self._cxx_resume_addr = 0
        signal.target = result
        return result

    def _run_unhandled_filter(self, signal, level):
        """SetUnhandledExceptionFilter callback at the unhandled
        point.  EXCEPTION_CONTINUE_EXECUTION (-1) resumes with the
        (possibly modified) context; anything else stays unhandled
        and is recorded on the signal."""
        if not self._unhandled_filter or signal.fault_context is None:
            return None
        ctx = signal.fault_context
        frame = seh.Frame(index=-1, rip=ctx["rip"], rsp=ctx["rsp"],
                          regs=dict(ctx["regs"]),
                          establisher=ctx["rsp"], level=level,
                          xmm=list(ctx.get("xmm") or [0] * 16))
        rec = self.dispatcher._write_exception_record(signal)
        ctx_addr = self.dispatcher._write_context(frame)
        pointers = self.alloc(16, 16)
        self.mem.write(pointers, struct.pack("<QQ", rec, ctx_addr))
        result = self.call_guest(self._unhandled_filter,
                                 [pointers]) & 0xFFFFFFFF
        result = result - (1 << 32) if result >> 31 else result
        self.dispatcher.dispatch_log.append(
            (signal.code, self._unhandled_filter,
             "unhandled-filter", result))
        if result == -1 and not (signal.flags
                                 & seh.EXCEPTION_NONCONTINUABLE):
            regs, rip = self.dispatcher._read_context(ctx_addr)
            return ("continue", regs, rip, level)
        signal.unhandled_reason = \
            f"unhandled filter returned {result}"
        return None

    def call_guest(self, addr, args=(), max_steps=50_000_000):
        cpu = self.cpu
        saved_regs = dict(cpu.reg)
        saved_xmm = list(cpu.xmm)
        saved_ymm = list(cpu.ymm)
        saved_zmm = list(cpu.zmm)
        saved_k = list(cpu.k)
        saved_rip = cpu.rip
        saved_flags = (cpu.zf, cpu.sf, cpu.cf, cpu.of)
        self._depth += 1
        level = self._depth
        # continuation context for exception dispatch: if this call
        # was made from a host trampoline, the guest caller frame is
        # at [saved rsp]; top-level calls have no guest caller
        continuation = None
        if saved_rip >= TRAMP_BASE and saved_regs.get("rsp"):
            try:
                ret = struct.unpack(
                    "<Q", self.mem.read(saved_regs["rsp"], 8))[0]
                continuation = {"regs": dict(saved_regs), "rip": ret,
                                "rsp": saved_regs["rsp"] + 8,
                                "xmm": list(saved_xmm)}
            except Exception:
                continuation = None
        self._call_stack.append((level, addr))
        try:
            stack_top = STACK_BASE + STACK_SIZE - self._depth * 0x200000
            rsp = (stack_top - 0x1000) & ~0xF
            # Win64: shadow space 32, stack args at rsp+32...
            for i, a in enumerate(args):
                if i >= 4:
                    self.mem.write(rsp + 32 + 8 * (i - 4),
                                   struct.pack("<Q", int(a) & 0xFFFFFFFFFFFFFFFF))
            regs = ["rcx", "rdx", "r8", "r9"]
            for i, a in enumerate(args[:4]):
                if isinstance(a, float):
                    bits = struct.unpack("<Q", struct.pack("<d", a))[0]
                    cpu.reg[regs[i]] = bits
                    cpu.xmm[i] = bits
                else:
                    cpu.reg[regs[i]] = int(a) & 0xFFFFFFFFFFFFFFFF
            rsp -= 8
            self.mem.write(rsp, struct.pack("<Q", HALT_ADDR))
            cpu.reg["rsp"] = rsp
            cpu.rip = addr
            while True:
                signal = None
                try:
                    cpu.run(max_steps=max_steps, halt_addr=HALT_ADDR)
                    return cpu.reg["rax"]
                except (Trap, GuestMemoryError) as exc:
                    signal = self._trap_signal(exc)
                except seh.GuestExceptionSignal as exc:
                    signal = exc
                except seh.ExecuteHandlerSignal as target:
                    # RtlUnwindEx / direct language-handler call
                    if self._apply_execute_target(target, level):
                        continue
                    raise
                if signal.target is not None:
                    if self._resume(signal.target, level):
                        continue
                    raise signal
                try:
                    result = self._dispatch(signal, level, continuation)
                except seh.ExecuteHandlerSignal as target:
                    # e.g. rethrow from a catch funclet whose handler
                    # frame belongs to this level
                    if self._apply_execute_target(target, level):
                        continue
                    raise
                if result is None:
                    if continuation is None:
                        # vectored continue handlers, then the
                        # unhandled-exception filter, get their say
                        # before the exception is reported unhandled
                        resumed = self.dispatcher.run_vectored_handlers(
                            signal, level, continue_handler=True)
                        if resumed is None:
                            resumed = self._run_unhandled_filter(
                                signal, level)
                        if resumed is not None \
                                and self._resume(resumed, level):
                            continue
                        raise seh.UnhandledGuestException(signal)
                    raise signal     # outer level continues dispatch
                if self._resume(result, level):
                    continue
                raise result
        finally:
            self._cxx_exception_stack = [
                e for e in self._cxx_exception_stack if e[2] < level]
            self._call_stack.pop()
            self._depth -= 1
            cpu.reg.clear()
            cpu.reg.update(saved_regs)
            cpu.xmm[:] = saved_xmm
            cpu.ymm[:] = saved_ymm
            cpu.zmm[:] = saved_zmm
            cpu.k[:] = saved_k
            cpu.rip = saved_rip
            cpu.zf, cpu.sf, cpu.cf, cpu.of = saved_flags

    def _apply_execute_target(self, target, level):
        if target.level not in (-1, level):
            return False
        if not getattr(target, "pending_done", False):
            for action in target.pending:
                action(self)
            target.pending_done = True
        if not target.target_rip and self._cxx_resume_addr:
            target.target_rip = self._cxx_resume_addr
            self._cxx_resume_addr = 0
        self._apply_target(target)
        return True

    def _apply_target(self, target):
        cpu = self.cpu
        for name, value in target.regs.items():
            if name in cpu.reg:
                cpu.reg[name] = value & 0xFFFFFFFFFFFFFFFF
        cpu.reg["rsp"] = target.rsp
        if target.rax is not None:
            cpu.reg["rax"] = target.rax & 0xFFFFFFFFFFFFFFFF
        cpu.rip = target.target_rip

    def _resume(self, result, level):
        """Apply a dispatch result if it targets this call level."""
        if isinstance(result, tuple):
            _tag, regs, rip, target_level = result
            if target_level != level:
                return False
            for name, value in regs.items():
                if name in self.cpu.reg:
                    self.cpu.reg[name] = value
            self.cpu.rip = rip
            return True
        if result.level != level:
            return False
        self._apply_target(result)
        return True

    # ------------------------------------------------------------- misc
    def _read_until(self, addr, limit, terminator):
        """Read up to limit bytes stopping at terminator, without
        crossing into unmapped pages past a short allocation."""
        out = bytearray()
        while len(out) < limit:
            chunk = min(256, limit - len(out))
            try:
                data = self.mem.read(addr + len(out), chunk)
            except GuestMemoryError:
                # shrink to the mapped prefix of this chunk
                data = b""
                for n in range(chunk - 1, 0, -1):
                    try:
                        data = self.mem.read(addr + len(out), n)
                        break
                    except GuestMemoryError:
                        continue
                out += data
                break
            out += data
            if terminator in bytes(out):
                break
        return bytes(out)

    def cstr(self, addr, limit=8192):
        if not addr:
            return ""
        return self._read_until(addr, limit, b"\0").split(b"\0")[0].decode(
            "utf-8", "replace")

    def wcstr(self, addr, limit=4096):
        if not addr:
            return ""
        raw = self._read_until(addr, limit * 2, b"\0\0")
        # find NUL wchar at an even offset
        end = -1
        for i in range(0, len(raw) - 1, 2):
            if raw[i] == 0 and raw[i + 1] == 0:
                end = i
                break
        if end >= 0:
            raw = raw[:end]
        return raw[:len(raw) // 2 * 2].decode("utf-16-le", "replace")

    def format_guest(self, fmt, cpu, first=1):
        out = []
        i = 0
        argi = first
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
            while j < len(fmt) and fmt[j].isdigit():
                width += fmt[j]
                j += 1
            prec = None
            if j < len(fmt) and fmt[j] == ".":
                j += 1
                p = ""
                while j < len(fmt) and fmt[j].isdigit():
                    p += fmt[j]
                    j += 1
                prec = int(p) if p else 0
            length = ""
            while j < len(fmt) and fmt[j] in "hlzjtL":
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
            bits = cpu.arg(argi)
            argi += 1
            if conv in "di":
                val = bits & 0xFFFFFFFF
                if val & 0x80000000:
                    val -= 1 << 32
                if "ll" in length or length == "z":
                    val = bits - (1 << 64) if bits >> 63 else bits
                spec = f"%{flags}{width}" + (f".{prec}" if prec is not None else "") + "d"
                out.append(spec % val)
            elif conv in "uxXo":
                val = bits & (0xFFFFFFFFFFFFFFFF if "ll" in length
                              or length == "z" else 0xFFFFFFFF)
                spec = f"%{flags}{width}" + (f".{prec}" if prec is not None else "") + conv
                out.append(spec % val)
            elif conv in "feEgGaA":
                val = struct.unpack("<d", struct.pack("<Q", bits))[0]
                spec = f"%{flags}{width}" + (f".{prec}" if prec is not None else "") + conv
                out.append(spec % val)
            elif conv == "c":
                out.append(chr(bits & 0xFF))
            elif conv == "s":
                s = self.wcstr(bits) if "l" in length else self.cstr(bits)
                if prec is not None:
                    s = s[:prec]
                out.append(s.rjust(int(width)) if width else s)
            elif conv == "p":
                out.append(f"{bits:016x}")
            elif conv == "n":
                if bits:
                    self.mem.write(bits, struct.pack(
                        "<i", sum(len(x) for x in out)))
            else:
                out.append("%" + conv)
            i = j
        return "".join(out)

    # --------------------------------------------------------- imports
    # data imports: the IAT slot must point at a guest memory cell,
    # not a code trampoline
    _DATA_IMPORTS = {
        "_tls_index": 0,
        "_Init_thread_epoch": 0xFFFFFFFF,
        "__security_cookie": 0x000079B97F4A7C15,
        "_fltused": 0x9875,
        "__guard_fids_table": 0,
        "__guard_fids_count": 0,
        "__guard_iat_table": 0,
        "__guard_iat_count": 0,
        "__guard_longjmp_table": 0,
        "__guard_longjmp_count": 0,
        "_onexitbegin": 0,
        "_onexitend": 0,
    }

    def register_import(self, name, fn):
        """Register/replace a host implementation for an imported
        symbol (e.g. OpenCL cl* entry points from gpu_device).
        Works before load_pe (normal import resolution) and after
        (patches the already-written IAT slots for that name and
        clears its missing_imports records).  This is how an
        emulated device intercepts guest kernel registration
        without the runtime knowing about GPUs."""
        self._stubs[name] = fn
        if self.pe is None:
            return
        label_suffix = f"!{name}"
        self.missing_imports = [
            m for m in self.missing_imports
            if not m.endswith(label_suffix)]
        for imp in self.pe.imports:
            if imp.name == name:
                stub = self._import_stub(imp.dll, imp.name, imp.ordinal)
                self.mem.write(self.load_base + imp.iat_rva,
                               struct.pack("<Q", stub))

    def _import_stub(self, dll, name, ordinal):
        label = f"{dll}!{name if name else '#' + str(ordinal)}"
        if name in self._DATA_IMPORTS:
            if name not in self._data_cells:
                cell = self.alloc(8, 16)
                self.mem.write(cell, struct.pack(
                    "<Q", self._DATA_IMPORTS[name]
                    & 0xFFFFFFFFFFFFFFFF))
                self._data_cells[name] = cell
            return self._data_cells[name]
        impl = self._stubs.get(name) if name else None
        if impl is None and name:
            impl = self._stubs.get(name.lstrip("_"))
        if impl is None:
            self.missing_imports.append(label)
            if self.strict_imports:
                def impl(cpu, label=label):
                    raise RuntimeError(f"unimplemented import {label}")
            else:
                def impl(cpu, label=label):
                    self.import_calls.append(label)
                    cpu.set_return(0)
        else:
            base_impl = impl

            def impl(cpu, label=label, base_impl=base_impl):
                self.import_calls.append(label)
                base_impl(cpu)
        return self.register_host(label, impl)

    def _farg(self, cpu, i):
        xmm = getattr(cpu, "xmm", None)
        if xmm is not None and i < len(xmm):
            return struct.unpack("<d", struct.pack(
                "<Q", xmm[i] & 0xFFFFFFFFFFFFFFFF))[0]
        return struct.unpack("<d", struct.pack("<Q", cpu.arg(i)))[0]

    def _fret(self, cpu, val):
        bits = struct.unpack("<Q", struct.pack("<d", float(val)))[0]
        if hasattr(cpu, "xmm") and cpu.xmm:
            cpu.xmm[0] = bits
        cpu.set_return(bits)

    def _farg32(self, cpu, i):
        # float argument: low 32 bits of xmm[i] (i<4) or of the
        # stack slot.  Reading it as a double (the old math1f)
        # turns e.g. 16.0f into a denormal ~0, which made a real
        # guest's floorf-based posterize produce a black frame
        # (MSX1PaletteQuantizer default render).
        xmm = getattr(cpu, "xmm", None)
        if xmm is not None and i < 4 and i < len(xmm):
            bits = xmm[i] & 0xFFFFFFFF
        else:
            bits = cpu.arg(i) & 0xFFFFFFFF
        return struct.unpack("<f", struct.pack("<I", bits))[0]

    def _fret32(self, cpu, val):
        bits = struct.unpack("<I", struct.pack("<f", float(val)))[0]
        if hasattr(cpu, "xmm") and cpu.xmm:
            cpu.xmm[0] = bits
        cpu.set_return(bits)

    def _build_stubs(self):
        S = {}

        def stub(names):
            def deco(fn):
                for n in names.split():
                    S[n] = fn
                return fn
            return deco

        def ret_const(v):
            def fn(cpu):
                cpu.set_return(v)
            return fn

        # ---- memory / CRT allocation
        @stub("malloc _malloc")
        def _malloc(cpu):
            cpu.set_return(self.alloc(cpu.arg(0)))

        @stub("calloc _calloc")
        def _calloc(cpu):
            cpu.set_return(self.alloc(cpu.arg(0) * cpu.arg(1)))

        @stub("realloc _realloc")
        def _realloc(cpu):
            old, size = cpu.arg(0), cpu.arg(1)
            if not old:
                cpu.set_return(self.alloc(size))
                return
            if not size:
                self.free(old)
                cpu.set_return(0)
                return
            addr = self.alloc(size)
            self.mem.write(addr, self.mem.read(
                old, min(size, self._alloc_sizes.get(old, size))))
            self.free(old)
            cpu.set_return(addr)

        @stub("free _free")
        def _free(cpu):
            self.free(cpu.arg(0))
            cpu.set_return(0)

        @stub("_msize")
        def _msize(cpu):
            cpu.set_return(self._alloc_sizes.get(cpu.arg(0), 0))

        @stub("aligned_alloc _aligned_malloc _aligned_realloc")
        def _aligned(cpu):
            # _aligned_malloc(size, align) / aligned_alloc(align, size)
            a, b = cpu.arg(0), cpu.arg(1)
            size = max(a, b)
            cpu.set_return(self.alloc(size, 64))

        S["_aligned_free"] = S["free"]
        S["_aligned_msize"] = S["_msize"]

        # ---- memory/string
        @stub("memcpy memmove _memcpy")
        def _memcpy(cpu):
            dst, src, n = cpu.arg(0), cpu.arg(1), cpu.arg(2)
            if n:
                self.mem.write(dst, self.mem.read(src, n))
            cpu.set_return(dst)

        @stub("memset _memset")
        def _memset(cpu):
            dst, val, n = cpu.arg(0), cpu.arg(1) & 0xFF, cpu.arg(2)
            if n:
                self.mem.write(dst, bytes([val]) * n)
            cpu.set_return(dst)

        @stub("memcmp")
        def _memcmp(cpu):
            a = self.mem.read(cpu.arg(0), cpu.arg(2))
            b = self.mem.read(cpu.arg(1), cpu.arg(2))
            cpu.set_return((a > b) - (a < b))

        @stub("memchr")
        def _memchr(cpu):
            data = self.mem.read(cpu.arg(0), cpu.arg(2))
            idx = data.find(bytes([cpu.arg(1) & 0xFF]))
            cpu.set_return(cpu.arg(0) + idx if idx >= 0 else 0)

        @stub("strlen lstrlenA")
        def _strlen(cpu):
            cpu.set_return(len(self.cstr(cpu.arg(0), 1 << 20)))

        @stub("wcslen lstrlenW")
        def _wcslen(cpu):
            cpu.set_return(len(self.wcstr(cpu.arg(0), 1 << 20)))

        @stub("strcpy lstrcpyA")
        def _strcpy(cpu):
            raw = self.cstr(cpu.arg(1), 1 << 20).encode() + b"\0"
            self.mem.write(cpu.arg(0), raw)
            cpu.set_return(cpu.arg(0))

        @stub("strncpy")
        def _strncpy(cpu):
            n = cpu.arg(2)
            raw = self.cstr(cpu.arg(1), 1 << 20).encode()[:n]
            self.mem.write(cpu.arg(0), raw.ljust(n, b"\0"))
            cpu.set_return(cpu.arg(0))

        @stub("strcat lstrcatA")
        def _strcat(cpu):
            dst = cpu.arg(0)
            raw = (self.cstr(dst, 1 << 20) +
                   self.cstr(cpu.arg(1), 1 << 20)).encode() + b"\0"
            self.mem.write(dst, raw)
            cpu.set_return(dst)

        @stub("strcmp _stricmp stricmp")
        def _strcmp(cpu):
            a, b = self.cstr(cpu.arg(0)), self.cstr(cpu.arg(1))
            cpu.set_return((a > b) - (a < b))

        @stub("strncmp _strnicmp strnicmp")
        def _strncmp(cpu):
            n = cpu.arg(2)
            a, b = self.cstr(cpu.arg(0))[:n], self.cstr(cpu.arg(1))[:n]
            cpu.set_return((a > b) - (a < b))

        @stub("strchr")
        def _strchr(cpu):
            s = self.cstr(cpu.arg(0), 1 << 20)
            idx = s.find(chr(cpu.arg(1) & 0xFF))
            cpu.set_return(cpu.arg(0) + idx if idx >= 0 else 0)

        @stub("strstr")
        def _strstr(cpu):
            s, sub = self.cstr(cpu.arg(0), 1 << 20), self.cstr(cpu.arg(1))
            idx = s.find(sub)
            cpu.set_return(cpu.arg(0) + idx if idx >= 0 else 0)

        @stub("strtol atoi atol")
        def _strtol(cpu):
            s = self.cstr(cpu.arg(0)).strip()
            try:
                val = int(s.split()[0], 0) if s else 0
            except Exception:
                val = 0
            cpu.set_return(val & 0xFFFFFFFFFFFFFFFF)

        @stub("strtod atof")
        def _strtod(cpu):
            s = self.cstr(cpu.arg(0)).strip()
            try:
                val = float(s.split()[0]) if s else 0.0
            except Exception:
                val = 0.0
            self._fret(cpu, val)

        @stub("qsort")
        def _qsort(cpu):
            base, n, size, cmp_fn = (cpu.arg(0), cpu.arg(1), cpu.arg(2),
                                     cpu.arg(3))
            elems = [self.mem.read(base + i * size, size) for i in range(n)]
            addrs = [self.alloc_bytes(e) for e in elems]

            def key_cmp(a, b):
                r = self.call_guest(cmp_fn, [a, b])
                return r - (1 << 64) if r >> 63 else r

            from functools import cmp_to_key
            order = sorted(range(n),
                           key=cmp_to_key(lambda i, j: key_cmp(addrs[i],
                                                               addrs[j])))
            for dst_i, src_i in enumerate(order):
                self.mem.write(base + dst_i * size, elems[src_i])
            cpu.set_return(0)

        @stub("bsearch")
        def _bsearch(cpu):
            key, base, n, size, cmp_fn = (cpu.arg(i) for i in range(5))
            lo, hi = 0, n - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                r = self.call_guest(cmp_fn, [key, base + mid * size])
                r = r - (1 << 64) if r >> 63 else r
                if r == 0:
                    cpu.set_return(base + mid * size)
                    return
                if r < 0:
                    hi = mid - 1
                else:
                    lo = mid + 1
            cpu.set_return(0)

        # ---- printf family
        @stub("sprintf _sprintf vsprintf")
        def _sprintf(cpu):
            dst = cpu.arg(0)
            text = self.format_guest(self.cstr(cpu.arg(1)), cpu, first=2)
            raw = text.encode() + b"\0"
            self.mem.write(dst, raw)
            cpu.set_return(len(raw) - 1)

        @stub("snprintf _snprintf vsnprintf _vsnprintf")
        def _snprintf(cpu):
            dst, cap = cpu.arg(0), cpu.arg(1)
            text = self.format_guest(self.cstr(cpu.arg(2)), cpu, first=3)
            raw = text.encode()
            if cap:
                self.mem.write(dst, raw[:cap - 1] + b"\0")
            cpu.set_return(len(raw))

        @stub("printf fprintf vfprintf")
        def _printf(cpu):
            first = 0 if self.cstr(cpu.arg(0), 64).find("%") >= 0 else 1
            text = self.format_guest(self.cstr(cpu.arg(first)), cpu,
                                     first=first + 1)
            self.debug_output.append(text)
            cpu.set_return(len(text))

        S["puts"] = lambda cpu: (self.debug_output.append(
            self.cstr(cpu.arg(0))), cpu.set_return(0))
        S["fputs"] = S["puts"]
        S["putchar"] = ret_const(0)
        S["fflush"] = ret_const(0)
        S["fopen"] = ret_const(0)
        S["fclose"] = ret_const(0)
        S["fread"] = ret_const(0)
        S["fwrite"] = lambda cpu: cpu.set_return(cpu.arg(2))
        S["__iob_func"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(bytes(0x90 * 3)))
        S["_errno"] = lambda cpu: cpu.set_return(self.alloc_bytes(bytes(4)))
        S["__errno"] = S["_errno"]

        # ---- math (double in xmm0/xmm1, float variants low 32 bits)
        def math1(fn):
            def impl(cpu):
                try:
                    self._fret(cpu, fn(self._farg(cpu, 0)))
                except (ValueError, OverflowError):
                    self._fret(cpu, float("nan"))
            return impl

        def math2(fn):
            def impl(cpu):
                try:
                    self._fret(cpu, fn(self._farg(cpu, 0),
                                       self._farg(cpu, 1)))
                except (ValueError, OverflowError, ZeroDivisionError):
                    self._fret(cpu, float("nan"))
            return impl

        def math1f(fn):
            def impl(cpu):
                try:
                    self._fret32(cpu, fn(self._farg32(cpu, 0)))
                except (ValueError, OverflowError):
                    self._fret32(cpu, float("nan"))
            return impl

        def math2f(fn):
            def impl(cpu):
                try:
                    self._fret32(cpu, fn(self._farg32(cpu, 0),
                                         self._farg32(cpu, 1)))
                except (ValueError, OverflowError, ZeroDivisionError):
                    self._fret32(cpu, float("nan"))
            return impl

        def c_round(x):
            # C round(): halfway away from zero (Python round()
            # is banker's rounding).
            return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)

        for name, fn in [("sin", math.sin), ("cos", math.cos),
                         ("tan", math.tan), ("asin", math.asin),
                         ("acos", math.acos), ("atan", math.atan),
                         ("sinh", math.sinh), ("cosh", math.cosh),
                         ("tanh", math.tanh), ("sqrt", math.sqrt),
                         ("exp", math.exp), ("log", math.log),
                         ("log10", math.log10), ("log2", math.log2),
                         ("floor", math.floor), ("ceil", math.ceil),
                         ("fabs", abs), ("round", c_round),
                         ("trunc", math.trunc)]:
            S[name] = math1(fn)
            S[name + "f"] = math1f(fn)
        for name, fn in [("pow", math.pow), ("atan2", math.atan2),
                         ("fmod", math.fmod), ("hypot", math.hypot),
                         ("fmin", min), ("fmax", max),
                         ("copysign", math.copysign)]:
            S[name] = math2(fn)
            S[name + "f"] = math2f(fn)
        S["ldexp"] = lambda cpu: self._fret(
            cpu, math.ldexp(self._farg(cpu, 0), _signed(cpu.arg(1))))
        S["frexp"] = lambda cpu: self._frexp(cpu)
        S["modf"] = lambda cpu: self._modf(cpu)
        S["abs"] = lambda cpu: cpu.set_return(
            abs(_signed(cpu.arg(0)) & 0xFFFFFFFF) & 0xFFFFFFFF)
        S["labs"] = S["abs"]
        S["rand"] = lambda cpu: self._rand(cpu)
        S["srand"] = lambda cpu: setattr(
            self, "_rand_state", cpu.arg(0) or 1) or cpu.set_return(0)
        S["time"] = lambda cpu: cpu.set_return(int(time.time()))
        S["clock"] = lambda cpu: cpu.set_return(
            int((time.time() - self._start) * 1000))

        # ---- process / CRT init
        @stub("exit _exit _Exit abort _abort quick_exit")
        def _exit(cpu):
            raise GuestExit(_signed(cpu.arg(0)))

        @stub("atexit _crt_atexit")
        def _atexit(cpu):
            self._atexit.append(cpu.arg(0))
            cpu.set_return(0)

        @stub("_onexit __dllonexit")
        def _onexit(cpu):
            self._atexit.append(cpu.arg(0))
            cpu.set_return(cpu.arg(0))

        # UCRT onexit table (MSX1PaletteQuantizer imports these;
        # they were missing and returned 0 through the generic
        # trampoline, which happened to be the success value but
        # dropped the registered destructors).
        @stub("_initialize_onexit_table")
        def _initialize_onexit_table(cpu):
            if cpu.arg(0):
                self.mem.write(cpu.arg(0), bytes(24))
            cpu.set_return(0)

        @stub("_register_onexit_function")
        def _register_onexit_function(cpu):
            self._atexit.append(cpu.arg(1))
            cpu.set_return(0)

        @stub("_execute_onexit_table _cexit")
        def _execute_onexit_table(cpu):
            fns, self._atexit = self._atexit, []
            for fn in reversed(fns):
                if fn:
                    self.call_guest(fn, [])
            cpu.set_return(0)

        S["DisableThreadLibraryCalls"] = ret_const(1)
        S["__std_type_info_destroy_list"] = ret_const(0)
        S["_seh_filter_dll"] = ret_const(0)  # EXCEPTION_CONTINUE_SEARCH

        @stub("?_Random_device@std@@YAIXZ")
        def _random_device(cpu):
            state = getattr(self, "_random_device_state", 0x9E3779B9)
            state ^= (state << 13) & 0xFFFFFFFF
            state ^= state >> 17
            state ^= (state << 5) & 0xFFFFFFFF
            self._random_device_state = state & 0xFFFFFFFF
            cpu.set_return(self._random_device_state)

        @stub("__stdio_common_vsprintf")
        def _stdio_common_vsprintf(cpu):
            # (options, buffer, count, format, locale, va_list)
            va = cpu.arg(5)
            mem = self.mem

            class VaCpu:
                def arg(self, i):
                    return struct.unpack(
                        "<Q", mem.read(va + i * 8, 8))[0]

            text = self.format_guest(self.cstr(cpu.arg(3)), VaCpu(),
                                     first=0)
            raw = text.encode("utf-8", "replace")
            cap = cpu.arg(2)
            if cap:
                raw = raw[:max(cap - 1, 0)]
            self.mem.write(cpu.arg(1), raw + b"\0")
            cpu.set_return(len(raw))

        @stub("_initterm")
        def _initterm(cpu):
            begin, end = cpu.arg(0), cpu.arg(1)
            addr = begin
            while addr < end:
                fn = struct.unpack("<Q", self.mem.read(addr, 8))[0]
                if fn:
                    self.call_guest(fn, [])
                addr += 8
            cpu.set_return(0)

        @stub("_initterm_e")
        def _initterm_e(cpu):
            begin, end = cpu.arg(0), cpu.arg(1)
            addr = begin
            while addr < end:
                fn = struct.unpack("<Q", self.mem.read(addr, 8))[0]
                if fn:
                    result = self.call_guest(fn, []) & 0xFFFFFFFF
                    if result:
                        cpu.set_return(result)
                        return
                addr += 8
            cpu.set_return(0)

        @stub("_Init_thread_header")
        def _init_thread_header(cpu):
            guard = cpu.arg(0)
            if self._init_thread_state.get(guard) == "done":
                self.mem.write(guard, struct.pack("<i", -1))
            else:
                self._init_thread_state[guard] = "building"
                self.mem.write(guard, struct.pack("<i", -1))
            cpu.set_return(0)

        @stub("_Init_thread_footer")
        def _init_thread_footer(cpu):
            guard = cpu.arg(0)
            self._init_thread_state[guard] = "done"
            self.mem.write(guard, struct.pack("<i", -1))
            cpu.set_return(0)

        @stub("_Init_thread_abort")
        def _init_thread_abort(cpu):
            guard = cpu.arg(0)
            self._init_thread_state.pop(guard, None)
            self.mem.write(guard, struct.pack("<i", 0))
            cpu.set_return(0)

        for n in ("_CrtDbgReport _CrtDbgReportW "
                  "__security_check_cookie _guard_check_icall "
                  "_guard_dispatch_icall _purecall "
                  "__GSHandlerCheckCommon _RTC_CheckEsp "
                  "_Init_thread_wait _Init_thread_notify "
                  "_register_thread_local_exe_atexit_callback "
                  "__scrt_initialize_crt __scrt_uninitialize_crt "
                  "_configure_narrow_argv _initialize_narrow_environment "
                  "_set_app_type __setusermatherr _fpreset "
                  "_controlfp_s __control87_2 _setmode _set_fmode "
                  "_set_new_mode _set_new_handler set_terminate "
                  "set_unexpected __std_terminate").split():
            S[n] = ret_const(0)
        S["__security_init_cookie"] = ret_const(0)
        S["_get_initial_narrow_environment"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(bytes(8)))
        S["__p___argv"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(struct.pack("<Q", self.alloc_bytes(bytes(8)))))
        S["__p___argc"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(struct.pack("<i", 0)))
        S["_invalid_parameter_noinfo"] = ret_const(0)
        S["_invalid_parameter_noinfo_noreturn"] = S["_exit"]
        S["_invoke_watson"] = S["_exit"]
        S["raise"] = ret_const(0)
        S["signal"] = ret_const(0)

        # setjmp/longjmp via saved register block
        @stub("_setjmp setjmp __intrinsic_setjmp")
        def _setjmp(cpu):
            buf = cpu.arg(0)
            ret_addr = struct.unpack(
                "<Q", self.mem.read(cpu.reg["rsp"], 8))[0]
            saved = [ret_addr, cpu.reg["rsp"] + 8, cpu.reg["rbx"],
                     cpu.reg["rbp"], cpu.reg["rsi"], cpu.reg["rdi"],
                     cpu.reg["r12"], cpu.reg["r13"], cpu.reg["r14"],
                     cpu.reg["r15"]]
            self.mem.write(buf, struct.pack("<10Q", *saved))
            cpu.set_return(0)

        @stub("longjmp _longjmp")
        def _longjmp(cpu):
            buf, val = cpu.arg(0), _signed(cpu.arg(1)) or 1
            saved = struct.unpack("<10Q", self.mem.read(buf, 80))
            (ret_addr, rsp, cpu.reg["rbx"], cpu.reg["rbp"], cpu.reg["rsi"],
             cpu.reg["rdi"], cpu.reg["r12"], cpu.reg["r13"],
             cpu.reg["r14"], cpu.reg["r15"]) = saved
            # trampoline return pops [rsp]; arrange it to pop ret_addr
            self.mem.write(rsp - 8, struct.pack("<Q", ret_addr))
            cpu.reg["rsp"] = rsp - 8
            cpu.set_return(val)

        # ---- Win32 kernel
        S["GetModuleHandleA"] = lambda cpu: cpu.set_return(self.load_base)
        S["GetModuleHandleW"] = S["GetModuleHandleA"]
        S["GetModuleHandleExA"] = lambda cpu: (
            self.mem.write(cpu.arg(2), struct.pack("<Q", self.load_base)),
            cpu.set_return(1))
        S["GetModuleHandleExW"] = S["GetModuleHandleExA"]

        @stub("LoadLibraryA LoadLibraryW LoadLibraryExA LoadLibraryExW")
        def _loadlib(cpu):
            cpu.set_return(0x00007F5000000000)

        @stub("GetProcAddress")
        def _getproc(cpu):
            name_p = cpu.arg(1)
            if name_p < 0x10000:
                cpu.set_return(0)
                return
            name = self.cstr(name_p)
            impl = self._stubs.get(name) or self._stubs.get(name.lstrip("_"))
            if impl is None:
                self.missing_imports.append(f"GetProcAddress!{name}")
                cpu.set_return(0)
            else:
                cpu.set_return(self.register_host(f"dyn!{name}", impl))

        S["FreeLibrary"] = ret_const(1)
        S["GetModuleFileNameA"] = lambda cpu: self._module_filename(cpu)
        S["GetModuleFileNameW"] = lambda cpu: self._module_filename(
            cpu, wide=True)
        S["GetCurrentProcess"] = ret_const(0xFFFFFFFFFFFFFFFF)
        S["GetCurrentThread"] = ret_const(0xFFFFFFFFFFFFFFFE)
        S["GetCurrentProcessId"] = ret_const(1)
        S["GetCurrentThreadId"] = ret_const(1)
        S["GetLastError"] = lambda cpu: cpu.set_return(self._last_error)
        S["SetLastError"] = lambda cpu: setattr(
            self, "_last_error", cpu.arg(0)) or cpu.set_return(0)
        S["IsDebuggerPresent"] = ret_const(0)
        S["OutputDebugStringA"] = lambda cpu: (
            self.debug_output.append(self.cstr(cpu.arg(0))),
            cpu.set_return(0))
        S["OutputDebugStringW"] = lambda cpu: (
            self.debug_output.append(self.wcstr(cpu.arg(0))),
            cpu.set_return(0))
        S["GetTickCount"] = lambda cpu: cpu.set_return(
            int((time.time() - self._start) * 1000) & 0xFFFFFFFF)
        S["GetTickCount64"] = lambda cpu: cpu.set_return(
            int((time.time() - self._start) * 1000))
        S["QueryPerformanceCounter"] = lambda cpu: self._qpc_impl(cpu)
        S["QueryPerformanceFrequency"] = lambda cpu: (
            self.mem.write(cpu.arg(0), struct.pack("<Q", 10_000_000)),
            cpu.set_return(1))
        S["Sleep"] = ret_const(0)
        S["SwitchToThread"] = ret_const(0)
        S["GetSystemTimeAsFileTime"] = lambda cpu: self.mem.write(
            cpu.arg(0), struct.pack(
                "<Q", int((time.time() + 11644473600) * 10_000_000))) \
            or cpu.set_return(0)
        S["GetSystemInfo"] = lambda cpu: self._system_info(cpu)
        S["IsProcessorFeaturePresent"] = ret_const(1)
        S["GetVersion"] = ret_const(0x000A0000)
        S["GetVersionExA"] = ret_const(1)
        S["GetVersionExW"] = ret_const(1)
        S["GetCommandLineA"] = lambda cpu: cpu.set_return(
            self.alloc_cstr("plugin.aex"))
        S["GetCommandLineW"] = S["GetCommandLineA"]
        S["GetEnvironmentVariableA"] = ret_const(0)
        S["GetEnvironmentVariableW"] = ret_const(0)
        S["ExpandEnvironmentStringsA"] = ret_const(0)
        S["GetCurrentDirectoryA"] = ret_const(0)
        S["GetTempPathA"] = ret_const(0)
        S["EncodePointer"] = lambda cpu: cpu.set_return(cpu.arg(0))
        S["DecodePointer"] = S["EncodePointer"]
        S["IsBadReadPtr"] = ret_const(0)
        S["IsBadWritePtr"] = ret_const(0)
        S["RaiseException"] = lambda cpu: self._raise_exception(cpu)

        def _set_unhandled_filter(cpu):
            prev = self._unhandled_filter
            self._unhandled_filter = cpu.arg(0)
            cpu.set_return(prev)
        S["SetUnhandledExceptionFilter"] = _set_unhandled_filter

        def _add_vectored(continue_handler):
            def impl(cpu):
                cpu.set_return(self.dispatcher.add_vectored_handler(
                    cpu.arg(0), cpu.arg(1), continue_handler))
            return impl

        def _remove_vectored(continue_handler):
            def impl(cpu):
                cpu.set_return(self.dispatcher.remove_vectored_handler(
                    cpu.arg(0), continue_handler))
            return impl
        S["AddVectoredExceptionHandler"] = _add_vectored(False)
        S["RtlAddVectoredExceptionHandler"] = S[
            "AddVectoredExceptionHandler"]
        S["RemoveVectoredExceptionHandler"] = _remove_vectored(False)
        S["RtlRemoveVectoredExceptionHandler"] = S[
            "RemoveVectoredExceptionHandler"]
        S["AddVectoredContinueHandler"] = _add_vectored(True)
        S["RtlAddVectoredContinueHandler"] = S[
            "AddVectoredContinueHandler"]
        S["RemoveVectoredContinueHandler"] = _remove_vectored(True)
        S["RtlRemoveVectoredContinueHandler"] = S[
            "RemoveVectoredContinueHandler"]
        S["RtlCaptureContext"] = lambda cpu: self._rtl_capture_context(cpu)
        S["RtlLookupFunctionEntry"] = \
            lambda cpu: self._rtl_lookup_function_entry(cpu)
        S["RtlVirtualUnwind"] = lambda cpu: self._rtl_virtual_unwind(cpu)
        S["RtlUnwindEx"] = lambda cpu: self._rtl_unwind_ex(cpu)
        S["RtlUnwind"] = lambda cpu: self._rtl_unwind(cpu)
        S["UnhandledExceptionFilter"] = ret_const(0)
        # language exception handlers (host implementations, seh.py)
        S["__C_specific_handler"] = \
            lambda cpu: seh.c_specific_handler(self, cpu)
        S["__CxxFrameHandler3"] = \
            lambda cpu: seh.cxx_frame_handler3(self, cpu)
        S["__GSHandlerCheck"] = \
            lambda cpu: seh.c_specific_handler(self, cpu)
        S["__GSHandlerCheck_SEH"] = S["__GSHandlerCheck"]
        S["__GSHandlerCheck_EH"] = \
            lambda cpu: seh.cxx_frame_handler3(self, cpu)
        S["_CxxThrowException"] = \
            lambda cpu: self._cxx_throw_exception(cpu)
        S["TerminateProcess"] = S["_exit"]
        S["ExitProcess"] = S["_exit"]
        S["GetExitCodeProcess"] = ret_const(1)

        # heap / virtual memory
        S["GetProcessHeap"] = ret_const(0x00007F6000000000)
        S["HeapCreate"] = ret_const(0x00007F6000000000)
        S["HeapDestroy"] = ret_const(1)
        S["HeapAlloc"] = lambda cpu: cpu.set_return(self.alloc(cpu.arg(2)))
        S["HeapReAlloc"] = lambda cpu: self._heap_realloc(cpu)
        S["HeapFree"] = lambda cpu: (self.free(cpu.arg(2)),
                                     cpu.set_return(1))
        S["HeapSize"] = lambda cpu: cpu.set_return(
            self._alloc_sizes.get(cpu.arg(2), 0))
        S["HeapValidate"] = ret_const(1)
        S["VirtualAlloc"] = lambda cpu: cpu.set_return(
            self.alloc(cpu.arg(1), 0x1000))
        S["VirtualFree"] = lambda cpu: (self.free(cpu.arg(0)),
                                        cpu.set_return(1))
        S["VirtualProtect"] = lambda cpu: (
            self.mem.write(cpu.arg(3), struct.pack("<I", 0x40))
            if cpu.arg(3) else None, cpu.set_return(1))
        S["VirtualQuery"] = ret_const(0)
        S["LocalAlloc"] = lambda cpu: cpu.set_return(self.alloc(cpu.arg(1)))
        S["LocalFree"] = lambda cpu: (self.free(cpu.arg(0)),
                                      cpu.set_return(0))
        S["GlobalAlloc"] = S["LocalAlloc"]
        S["GlobalFree"] = S["LocalFree"]
        S["GlobalLock"] = lambda cpu: cpu.set_return(cpu.arg(0))
        S["GlobalUnlock"] = ret_const(1)
        S["GlobalSize"] = lambda cpu: cpu.set_return(
            self._alloc_sizes.get(cpu.arg(0), 0))

        # synchronisation / threads (single-threaded guest model)
        for n in ("InitializeCriticalSection InitializeCriticalSectionAndSpinCount "
                  "DeleteCriticalSection EnterCriticalSection "
                  "LeaveCriticalSection InitializeSRWLock "
                  "AcquireSRWLockExclusive ReleaseSRWLockExclusive "
                  "AcquireSRWLockShared ReleaseSRWLockShared "
                  "InitializeConditionVariable WakeConditionVariable "
                  "WakeAllConditionVariable InitializeSListHead").split():
            S[n] = ret_const(0)
        S["TryEnterCriticalSection"] = ret_const(1)
        S["SleepConditionVariableSRW"] = ret_const(1)
        S["SleepConditionVariableCS"] = ret_const(1)
        S["CreateMutexA"] = ret_const(0x1001)
        S["CreateMutexW"] = ret_const(0x1001)
        S["CreateEventA"] = ret_const(0x1002)
        S["CreateEventW"] = ret_const(0x1002)
        S["SetEvent"] = ret_const(1)
        S["ResetEvent"] = ret_const(1)
        S["WaitForSingleObject"] = ret_const(0)
        S["WaitForSingleObjectEx"] = ret_const(0)
        S["WaitForMultipleObjects"] = ret_const(0)
        S["WaitForMultipleObjectsEx"] = ret_const(0)
        S["CloseHandle"] = ret_const(1)
        S["TryAcquireSRWLockExclusive"] = ret_const(1)
        S["TryAcquireSRWLockShared"] = ret_const(1)
        S["InitializeCriticalSectionEx"] = ret_const(1)

        def _exit_code_thread(cpu):
            if cpu.arg(1):
                self.mem.write(cpu.arg(1), struct.pack("<I", 0))
            cpu.set_return(1)
        S["GetExitCodeThread"] = _exit_code_thread

        def _startup_info(cpu):
            addr = cpu.arg(0)
            if addr:
                self.mem.write(addr, bytes(104))
                self.mem.write(addr, struct.pack("<I", 104))  # cb
            cpu.set_return(0)
        S["GetStartupInfoA"] = _startup_info
        S["GetStartupInfoW"] = _startup_info

        def _pc_to_file_header(cpu):
            pc, base_p = cpu.arg(0), cpu.arg(1)
            size = 0
            if self.pe is not None:
                size = max((s.virtual_address + s.virtual_size
                            for s in self.pe.sections), default=0)
            inside = self.load_base <= pc < self.load_base + size
            if base_p:
                self.mem.write(base_p, struct.pack(
                    "<Q", self.load_base if inside else 0))
            cpu.set_return(self.load_base if inside else 0)
        S["RtlPcToFileHeader"] = _pc_to_file_header
        S["ExitThread"] = S["_exit"]
        S["FreeLibraryAndExitThread"] = S["_exit"]
        S["CreateThread"] = ret_const(0x1003)   # recorded, not run
        S["_beginthreadex"] = ret_const(0x1003)
        S["GetThreadPriority"] = ret_const(0)
        S["SetThreadPriority"] = ret_const(1)
        S["TlsAlloc"] = lambda cpu: self._tls_alloc(cpu)
        S["TlsFree"] = ret_const(1)
        S["TlsGetValue"] = lambda cpu: cpu.set_return(
            self._tls.get(cpu.arg(0), 0))
        S["TlsSetValue"] = lambda cpu: self._tls_set(cpu)
        S["FlsAlloc"] = S["TlsAlloc"]
        S["FlsGetValue"] = S["TlsGetValue"]
        S["FlsSetValue"] = S["TlsSetValue"]
        S["FlsFree"] = ret_const(1)

        def interlocked(op):
            def impl(cpu):
                ptr = cpu.arg(0)
                cur = struct.unpack("<i", self.mem.read(ptr, 4))[0]
                new = op(cur, _signed(cpu.arg(1)))
                self.mem.write(ptr, struct.pack("<i", new))
                cpu.set_return(cur & 0xFFFFFFFF)
            return impl

        S["InterlockedIncrement"] = interlocked(lambda c, _v: c + 1)
        S["InterlockedDecrement"] = interlocked(lambda c, _v: c - 1)
        S["InterlockedExchange"] = interlocked(lambda c, v: v)
        S["InterlockedExchangeAdd"] = interlocked(lambda c, v: c + v)
        S["InterlockedCompareExchange"] = lambda cpu: self._cmpxchg(cpu)
        S["InterlockedFlushSList"] = ret_const(0)

        # files / registry / UI: honest failure values
        S["CreateFileA"] = ret_const(0xFFFFFFFFFFFFFFFF)
        S["CreateFileW"] = S["CreateFileA"]
        S["ReadFile"] = ret_const(0)
        S["WriteFile"] = ret_const(0)
        S["GetFileSize"] = ret_const(0xFFFFFFFF)
        S["GetFileSizeEx"] = ret_const(0)
        S["SetFilePointer"] = ret_const(0xFFFFFFFF)
        S["SetFilePointerEx"] = ret_const(0)
        S["GetFileAttributesA"] = ret_const(0xFFFFFFFF)
        S["GetFileAttributesW"] = S["GetFileAttributesA"]
        S["DeleteFileA"] = ret_const(0)
        S["FindFirstFileA"] = S["CreateFileA"]
        S["FindFirstFileW"] = S["CreateFileA"]
        S["FindFirstFileExA"] = S["CreateFileA"]
        S["FindFirstFileExW"] = S["CreateFileA"]
        S["FindNextFileA"] = ret_const(0)
        S["FindNextFileW"] = ret_const(0)
        S["FindClose"] = ret_const(1)
        S["GetFileType"] = ret_const(1)          # FILE_TYPE_DISK
        S["SetStdHandle"] = ret_const(1)
        S["FlushFileBuffers"] = ret_const(1)
        S["GetConsoleOutputCP"] = ret_const(65001)
        S["GetConsoleCP"] = ret_const(65001)
        S["GetACP"] = ret_const(1252)
        S["GetOEMCP"] = ret_const(437)
        S["IsValidCodePage"] = lambda cpu: cpu.set_return(
            1 if cpu.arg(0) in (0, 437, 1252, 1200, 1201, 65001) else 0)

        def _cp_info(cpu):
            addr = cpu.arg(1)
            if addr:
                self.mem.write(addr, bytes(20))
                self.mem.write(addr, struct.pack("<I", 1))  # MaxCharSize
                self.mem.write(addr + 4, b"?\0")             # DefaultChar
            cpu.set_return(1)
        S["GetCPInfo"] = _cp_info
        S["GetCPInfoExA"] = _cp_info
        S["GetCPInfoExW"] = _cp_info

        def _env_strings_w(cpu):
            raw = "PATH=C:\\ae\0\0".encode("utf-16-le")
            cpu.set_return(self.alloc_bytes(raw))
        S["GetEnvironmentStringsW"] = _env_strings_w
        S["GetEnvironmentStringsA"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(b"PATH=C:\\ae\0\0"))
        S["FreeEnvironmentStringsW"] = ret_const(1)
        S["FreeEnvironmentStringsA"] = ret_const(1)

        def _lc_map_w(cpu):
            # LCMapStringW(locale, flags, src, src_len, dst, dst_len)
            flags, src, src_len = cpu.arg(1), cpu.arg(2), _signed(cpu.arg(3))
            dst, dst_len = cpu.arg(4), _signed(cpu.arg(5))
            text = self.wcstr(src)
            if src_len >= 0:
                text = text[:src_len]
            if flags & 0x00000200:      # LCMAP_UPPERCASE
                text = text.upper()
            elif flags & 0x00000100:    # LCMAP_LOWERCASE
                text = text.lower()
            raw = text.encode("utf-16-le") + b"\0\0"
            need = len(raw) // 2
            if dst and dst_len >= need:
                self.mem.write(dst, raw)
            cpu.set_return(need)
        S["LCMapStringW"] = _lc_map_w
        S["LCMapStringEx"] = _lc_map_w

        def _string_type_w(cpu):
            # GetStringTypeW(info_type, src, len, out WORDs)
            src, n, out = cpu.arg(1), _signed(cpu.arg(2)), cpu.arg(3)
            text = self.wcstr(src)
            if n < 0:
                n = len(text)
            for i in range(n):
                ch = text[i] if i < len(text) else "\0"
                v = 0
                if ch.isalpha():
                    v |= 0x0001          # C1_ALPHA
                if ch.isupper():
                    v |= 0x0002          # C1_UPPER
                if ch.islower():
                    v |= 0x0004          # C1_LOWER
                if ch.isdigit():
                    v |= 0x0008          # C1_DIGIT
                if ch.isspace():
                    v |= 0x0020          # C1_SPACE
                if out:
                    self.mem.write(out + 2 * i, struct.pack("<H", v))
            cpu.set_return(1)
        S["GetStringTypeW"] = _string_type_w
        S["GetStringTypeA"] = _string_type_w

        def _shell_execute(cpu):
            self.debug_output.append(
                f"ShellExecute: {self.cstr(cpu.arg(2))}")
            cpu.set_return(33)           # >32: success per Win32 docs
        S["ShellExecuteA"] = _shell_execute
        S["ShellExecuteW"] = _shell_execute
        S["RegOpenKeyExA"] = ret_const(2)
        S["RegOpenKeyExW"] = ret_const(2)
        S["RegQueryValueExA"] = ret_const(2)
        S["RegQueryValueExW"] = ret_const(2)
        S["RegCloseKey"] = ret_const(0)
        S["MessageBoxA"] = ret_const(1)
        S["MessageBoxW"] = ret_const(1)
        S["GetActiveWindow"] = ret_const(0)
        S["GetForegroundWindow"] = ret_const(0)
        S["GetDesktopWindow"] = ret_const(0)
        S["GetDC"] = ret_const(0)
        S["ReleaseDC"] = ret_const(1)
        S["FormatMessageA"] = ret_const(0)
        S["FormatMessageW"] = ret_const(0)
        S["MultiByteToWideChar"] = lambda cpu: self._mb2wc(cpu)
        S["WideCharToMultiByte"] = lambda cpu: self._wc2mb(cpu)
        S["CharUpperA"] = lambda cpu: cpu.set_return(cpu.arg(0))
        S["CharLowerA"] = S["CharUpperA"]
        S["lstrcmpA"] = S["strcmp"]
        S["lstrcmpiA"] = S["strcmp"]
        S["wsprintfA"] = S["sprintf"]
        S["wvsprintfA"] = S["sprintf"]

        # ---- stack probe: stack region is fully mapped; rax (size)
        # must be preserved for the caller's sub rsp, rax
        S["__chkstk"] = lambda cpu: None
        S["_alloca_probe"] = S["__chkstk"]
        S["__chkstk_ms"] = S["__chkstk"]

        # ---- secure CRT / wide strings (real implementations)
        def secure_copy(cpu, wide=False, counted=False):
            dst, dst_size, src = cpu.arg(0), cpu.arg(1), cpu.arg(2)
            if not dst or not dst_size:
                cpu.set_return(22)          # EINVAL
                return
            count = cpu.arg(3) if counted else None
            if wide:
                text = self.wcstr(src)
                if count is not None:
                    text = text[:count]
                raw = (text.encode("utf-16-le") + b"\0\0")
                raw = raw[:max(dst_size - 1, 0) * 2] + b"\0\0"
            else:
                text = self.cstr(src)
                if count is not None:
                    text = text[:count]
                raw = text.encode() + b"\0"
                raw = raw[:max(dst_size - 1, 0)] + b"\0"
            self.mem.write(dst, raw)
            cpu.set_return(0)

        S["strcpy_s"] = lambda cpu: secure_copy(cpu)
        S["strncpy_s"] = lambda cpu: secure_copy(cpu, counted=True)
        S["wcscpy_s"] = lambda cpu: secure_copy(cpu, wide=True)
        S["wcsncpy_s"] = lambda cpu: secure_copy(
            cpu, wide=True, counted=True)

        @stub("memcpy_s memmove_s")
        def _memcpy_s(cpu):
            dst, dst_size, src, n = (cpu.arg(i) for i in range(4))
            if n > dst_size:
                cpu.set_return(22)
                return
            if n:
                self.mem.write(dst, self.mem.read(src, n))
            cpu.set_return(0)

        @stub("strcat_s")
        def _strcat_s(cpu):
            dst, dst_size, src = cpu.arg(0), cpu.arg(1), cpu.arg(2)
            cur = self.cstr(dst)
            raw = (cur + self.cstr(src)).encode() + b"\0"
            if len(raw) > dst_size:
                cpu.set_return(34)          # ERANGE
                return
            self.mem.write(dst, raw)
            cpu.set_return(0)

        @stub("wcscpy wcsncpy")
        def _wcscpy(cpu):
            dst = cpu.arg(0)
            text = self.wcstr(cpu.arg(1))
            self.mem.write(dst, text.encode("utf-16-le") + b"\0\0")
            cpu.set_return(dst)

        @stub("wcscat")
        def _wcscat(cpu):
            dst = cpu.arg(0)
            text = self.wcstr(dst) + self.wcstr(cpu.arg(1))
            self.mem.write(dst, text.encode("utf-16-le") + b"\0\0")
            cpu.set_return(dst)

        @stub("wcscmp wcsncmp _wcsicmp")
        def _wcscmp(cpu):
            a, b = self.wcstr(cpu.arg(0)), self.wcstr(cpu.arg(1))
            cpu.set_return((a > b) - (a < b))

        @stub("_stricmp _strnicmp lstrcmpiW")
        def _stricmp(cpu):
            a = self.cstr(cpu.arg(0)).lower()
            b = self.cstr(cpu.arg(1)).lower()
            cpu.set_return((a > b) - (a < b))

        @stub("wmemcpy wmemmove")
        def _wmemcpy(cpu):
            dst, src, n = cpu.arg(0), cpu.arg(1), cpu.arg(2)
            if n:
                self.mem.write(dst, self.mem.read(src, n * 2))
            cpu.set_return(dst)

        @stub("wmemset")
        def _wmemset(cpu):
            dst, val, n = cpu.arg(0), cpu.arg(1) & 0xFFFF, cpu.arg(2)
            if n:
                self.mem.write(dst, struct.pack("<H", val) * n)
            cpu.set_return(dst)

        @stub("atoi atol")
        def _atoi(cpu):
            try:
                cpu.set_return(int(self.cstr(cpu.arg(0)).strip() or 0))
            except ValueError:
                cpu.set_return(0)

        @stub("atof")
        def _atof(cpu):
            try:
                self._fret(cpu, float(self.cstr(cpu.arg(0)).strip()))
            except ValueError:
                self._fret(cpu, 0.0)

        @stub("strtoll _strtoi64 strtoull _strtoui64")
        def _strtoll(cpu):
            text = self.cstr(cpu.arg(0)).strip()
            base = cpu.arg(2) or 10
            try:
                val = int(text, base)
            except ValueError:
                val = 0
            if cpu.arg(1):
                self.mem.write(cpu.arg(1), struct.pack(
                    "<Q", cpu.arg(0) + len(text)))
            cpu.set_return(val & 0xFFFFFFFFFFFFFFFF)

        # ---- C++ runtime allocation / errors
        @stub("??2@YAPEAX_K@Z ??_U@YAPEAX_K@Z "
              "??2@YAPEAX_KAEBUnothrow_t@std@@@Z")
        def _operator_new(cpu):
            cpu.set_return(self.alloc(max(cpu.arg(0), 1)))

        @stub("??3@YAXPEAX@Z ??_V@YAXPEAX@Z ??3@YAXPEAX_K@Z "
              "??_V@YAXPEAX_K@Z")
        def _operator_delete(cpu):
            self.free(cpu.arg(0))
            cpu.set_return(0)

        def cxx_error(name):
            def impl(cpu):
                raise GuestExit(0, name)
            return impl

        for n in ("?_Xbad_alloc@std@@YAXXZ ?_Xlength_error@std@@YAXPEBD@Z "
                  "?_Xout_of_range@std@@YAXPEBD@Z "
                  "?_Xinvalid_argument@std@@YAXPEBD@Z "
                  "?_Xoverflow_error@std@@YAXPEBD@Z "
                  "?_Xruntime_error@std@@YAXPEBD@Z "
                  "?terminate@std@@YAXXZ").split():
            S[n] = cxx_error(n)
        S["__CxxFrameHandler4"] = \
            lambda cpu: seh.cxx_frame_handler4(self, cpu)
        S["__GSHandlerCheck_EH4"] = S["__CxxFrameHandler4"]
        S["__std_terminate"] = cxx_error("__std_terminate")
        S["_register_thread_local_exe_atexit_callback"] = \
            lambda cpu: (self._atexit.append(cpu.arg(0)),
                         cpu.set_return(0))[1]

        # ---- file mapping / crypto / COM failure-or-basic values
        S["CreateFileMappingA"] = ret_const(0x1004)
        S["CreateFileMappingW"] = S["CreateFileMappingA"]
        S["MapViewOfFile"] = lambda cpu: cpu.set_return(
            self.alloc(max(cpu.arg(4), 0x10000), 0x1000))
        S["UnmapViewOfFile"] = ret_const(1)
        S["FlushViewOfFile"] = ret_const(1)

        @stub("BCryptGenRandom CryptGenRandom")
        def _gen_random(cpu):
            buf, size = cpu.arg(1), cpu.arg(2)
            if buf and size:
                state = self._rand_state
                out = bytearray()
                while len(out) < size:
                    state = (state * 214013 + 2531011) & 0xFFFFFFFF
                    out += struct.pack("<I", state)
                self._rand_state = state
                self.mem.write(buf, bytes(out[:size]))
            cpu.set_return(0)

        S["CoInitialize"] = ret_const(0)
        S["CoInitializeEx"] = ret_const(0)
        S["OleInitialize"] = ret_const(0)
        S["CoUninitialize"] = ret_const(0)
        S["OleUninitialize"] = ret_const(0)
        S["CoCreateInstance"] = ret_const(0x80004002)   # E_NOINTERFACE
        S["CoTaskMemAlloc"] = lambda cpu: cpu.set_return(
            self.alloc(cpu.arg(0)))
        S["CoTaskMemFree"] = S["free"]
        S["SysAllocString"] = lambda cpu: cpu.set_return(
            self.alloc_bytes(self.wcstr(cpu.arg(0)).encode("utf-16-le")
                             + b"\0\0"))
        S["SysFreeString"] = ret_const(0)
        S["VariantInit"] = lambda cpu: (
            self.mem.write(cpu.arg(0), bytes(24)), cpu.set_return(0))[1]
        S["SHGetFolderPathA"] = ret_const(0x80004005)
        S["SHGetFolderPathW"] = S["SHGetFolderPathA"]
        S["SHGetKnownFolderPath"] = S["SHGetFolderPathA"]
        S["GetFileVersionInfoSizeA"] = ret_const(0)
        S["GetFileVersionInfoSizeW"] = ret_const(0)
        S["GetFileVersionInfoA"] = ret_const(0)
        S["GetFileVersionInfoW"] = ret_const(0)
        S["VerQueryValueA"] = ret_const(0)
        S["VerQueryValueW"] = ret_const(0)
        S["GetStdHandle"] = ret_const(0x1005)
        S["WriteConsoleA"] = ret_const(1)
        S["WriteConsoleW"] = ret_const(1)
        S["ReadConsoleA"] = ret_const(0)
        S["GetConsoleMode"] = ret_const(0)
        S["timeGetTime"] = S["GetTickCount"]
        S["CreateSemaphoreA"] = ret_const(0x1006)
        S["CreateSemaphoreW"] = S["CreateSemaphoreA"]
        S["ReleaseSemaphore"] = ret_const(1)
        S["ReleaseMutex"] = ret_const(1)
        S["OpenMutexA"] = ret_const(0)
        S["OpenMutexW"] = ret_const(0)
        S["DuplicateHandle"] = ret_const(0)
        S["GetHandleInformation"] = ret_const(0)
        S["VirtualAllocEx"] = lambda cpu: cpu.set_return(
            self.alloc(cpu.arg(2), 0x1000))
        S["VirtualQueryEx"] = ret_const(0)
        S["IsWow64Process"] = lambda cpu: (
            self.mem.write(cpu.arg(1), struct.pack("<I", 0))
            if cpu.arg(1) else None, cpu.set_return(1))[1]
        S["GetNativeSystemInfo"] = S["GetSystemInfo"]
        S["RtlZeroMemory"] = lambda cpu: (
            self.mem.write(cpu.arg(0), bytes(cpu.arg(1))),
            cpu.set_return(0))[1]
        S["RtlFillMemory"] = lambda cpu: (
            self.mem.write(cpu.arg(0),
                           bytes([cpu.arg(2) & 0xFF]) * cpu.arg(1)),
            cpu.set_return(0))[1]
        S["RtlMoveMemory"] = S["memcpy"]
        S["RtlCopyMemory"] = S["memcpy"]
        S["RtlCompareMemory"] = lambda cpu: cpu.set_return(cpu.arg(2))

        # ---- GDI/USER: honest failure values (no window station)
        for n in ("CreateWindowExA CreateWindowExW RegisterClassExA "
                  "RegisterClassExW DefWindowProcA DefWindowProcW "
                  "GetMessageA GetMessageW PeekMessageA PeekMessageW "
                  "DispatchMessageA DispatchMessageW TranslateMessage "
                  "PostMessageA PostMessageW SendMessageA SendMessageW "
                  "SetWindowTextA SetWindowTextW GetWindowTextA "
                  "GetWindowTextW CreateCompatibleDC CreateDIBSection "
                  "SelectObject DeleteObject BitBlt GetObjectA "
                  "GetObjectW CreateFontIndirectA CreateFontIndirectW "
                  "GetSystemMetrics ShowWindow DestroyWindow").split():
            S[n] = ret_const(0)
        S["SetPixel"] = ret_const(0xFFFFFFFF)
        S["GetPixel"] = ret_const(0xFFFFFFFF)
        return S

    # small helpers ------------------------------------------------------
    def _frexp(self, cpu):
        mant, exp = math.frexp(self._farg(cpu, 0))
        if cpu.arg(1):
            self.mem.write(cpu.arg(1), struct.pack("<i", exp))
        self._fret(cpu, mant)

    def _modf(self, cpu):
        frac, whole = math.modf(self._farg(cpu, 0))
        if cpu.arg(1):
            self.mem.write(cpu.arg(1), struct.pack("<d", whole))
        self._fret(cpu, frac)

    def _rand(self, cpu):
        self._rand_state = (self._rand_state * 214013 + 2531011) \
            & 0xFFFFFFFF
        cpu.set_return((self._rand_state >> 16) & 0x7FFF)

    def _qpc_impl(self, cpu):
        self._qpc += 1000
        self.mem.write(cpu.arg(0), struct.pack("<Q", self._qpc))
        cpu.set_return(1)

    def _system_info(self, cpu):
        addr = cpu.arg(0)
        self.mem.write(addr, bytes(48))
        self.mem.write(addr, struct.pack("<H", 9))        # AMD64
        self.mem.write(addr + 4, struct.pack("<I", 0x1000))
        self.mem.write(addr + 32, struct.pack("<I", 1))   # processors
        cpu.set_return(0)

    def _module_filename(self, cpu, wide=False):
        buf, size = cpu.arg(1), cpu.arg(2)
        text = "C:\\ae\\plugin.aex"
        if wide:
            raw = text.encode("utf-16-le")
            if buf and size:
                self.mem.write(buf, raw[:2 * (size - 1)] + b"\0\0")
            cpu.set_return(min(len(text), size))
        else:
            raw = text.encode()
            if buf and size:
                self.mem.write(buf, raw[:size - 1] + b"\0")
            cpu.set_return(min(len(raw), size))

    def _heap_realloc(self, cpu):
        old, size = cpu.arg(2), cpu.arg(3)
        addr = self.alloc(size)
        if old:
            self.mem.write(addr, self.mem.read(
                old, min(size, self._alloc_sizes.get(old, size))))
            self.free(old)
        cpu.set_return(addr)

    def _tls_alloc(self, cpu):
        idx = self._tls_next
        self._tls_next += 1
        cpu.set_return(idx)

    def _tls_set(self, cpu):
        self._tls[cpu.arg(0)] = cpu.arg(1)
        if cpu.arg(0) < 64:
            self.mem.write(self._tls_slots + 8 * cpu.arg(0),
                           struct.pack("<Q", cpu.arg(1)))
        cpu.set_return(1)

    def _cmpxchg(self, cpu):
        ptr, exch, comp = cpu.arg(0), cpu.arg(1), cpu.arg(2)
        cur = struct.unpack("<I", self.mem.read(ptr, 4))[0]
        if cur == comp & 0xFFFFFFFF:
            self.mem.write(ptr, struct.pack("<I", exch & 0xFFFFFFFF))
        cpu.set_return(cur)

    def _mb2wc(self, cpu):
        # (cp, flags, src, src_len, dst, dst_cap); src_len<0 means
        # NUL-terminated.  Read exactly src_len bytes (the CRT locale
        # init converts all 256 byte values, including NUL).  With
        # MB_ERR_INVALID_CHARS (flags&1) undefined CP1252 bytes fail
        # the whole conversion, as on Windows (Flinch CRT measured).
        cp, flags = cpu.arg(0), cpu.arg(1)
        src, n, dst, cap = cpu.arg(2), _signed(cpu.arg(3)), cpu.arg(4), \
            _signed(cpu.arg(5))
        if n >= 0:
            raw = self.mem.read(src, n)
        else:
            raw = self._read_until(src, 8192, b"\0").split(b"\0")[0] + b"\0"
        codec = "cp1252" if cp in (0, 1252) else "latin-1"
        try:
            text = raw.decode(codec)
        except UnicodeDecodeError:
            if flags & 1:
                cpu.set_return(0)
                return
            text = raw.decode(codec, "replace")
        need = len(text)
        if dst and cap > 0:
            out = text.encode("utf-16-le")[:2 * cap]
            self.mem.write(dst, out)
            cpu.set_return(min(need, cap))
        else:
            cpu.set_return(need)

    def _wc2mb(self, cpu):
        # Explicit src_len converts exactly that many UTF-16 code
        # units, embedded NULs included (Windows semantics; the
        # Flinch CRT converts its environment block this way --
        # measured divergence from the C++ host, which already did
        # this).  src_len<0 is NUL-terminated, terminator included.
        src, n, dst, cap = cpu.arg(2), _signed(cpu.arg(3)), cpu.arg(4), \
            _signed(cpu.arg(5))
        if n >= 0:
            text = self.mem.read(src, 2 * n).decode(
                "utf-16-le", "replace")
            raw_all = text.encode("cp1252", "replace")
            need = len(raw_all)
        else:
            text = self.wcstr(src)
            raw_all = text.encode("cp1252", "replace") + b"\0"
            need = len(raw_all)
        if dst and cap > 0:
            self.mem.write(dst, raw_all[:cap])
            cpu.set_return(min(need, cap))
        else:
            cpu.set_return(need)

    # ------------------------------------------------------- exceptions
    def _caller_context(self, cpu):
        rsp = cpu.reg["rsp"]
        ret = struct.unpack("<Q", self.mem.read(rsp, 8))[0]
        regs = dict(cpu.reg)
        regs["rsp"] = rsp + 8
        return {"regs": regs, "rip": ret, "rsp": rsp + 8,
                "xmm": list(cpu.xmm)}, ret

    def _raise_exception(self, cpu):
        code, flags, nparams, params_ptr = (cpu.arg(i) for i in range(4))
        params = []
        for i in range(min(nparams, 15)):
            params.append(struct.unpack(
                "<Q", self.mem.read(params_ptr + 8 * i, 8))[0])
        context, ret = self._caller_context(cpu)
        raise seh.GuestExceptionSignal(code, flags, ret, params, context)

    def _cxx_throw_exception(self, cpu):
        obj, throw_info = cpu.arg(0), cpu.arg(1)
        if not obj and not throw_info:
            if not self._cxx_exception_stack:
                raise GuestExit(0, "rethrow with no active exception")
            obj, throw_info = self._cxx_exception_stack[-1][:2]
        context, ret = self._caller_context(cpu)
        raise seh.GuestExceptionSignal(
            seh.CPP_EXCEPTION_CODE, seh.EXCEPTION_NONCONTINUABLE, ret,
            [0x19930520, obj, throw_info, self.load_base], context)

    def _rtl_capture_context(self, cpu):
        context, ret = self._caller_context(cpu)
        frame = seh.Frame(index=0, rip=ret, rsp=context["rsp"],
                          regs=context["regs"], establisher=context["rsp"],
                          level=0, xmm=context["xmm"])
        addr = self.dispatcher._write_context(frame)
        self.mem.write(cpu.arg(0), self.mem.read(addr, 0x4D0))
        cpu.set_return(0)

    def _rtl_lookup_function_entry(self, cpu):
        fn = self.dispatcher.lookup_function(cpu.arg(0))
        if fn is None:
            cpu.set_return(0)
            return
        if cpu.arg(1):
            self.mem.write(cpu.arg(1), struct.pack("<Q", self.load_base))
        addr = self.alloc(12, 16)
        self.mem.write(addr, struct.pack(
            "<III", fn.begin_rva, fn.end_rva, fn.unwind_rva))
        cpu.set_return(addr)

    def _rtl_virtual_unwind(self, cpu):
        # (HandlerType, ImageBase, ControlPc, FunctionEntry,
        #  ContextRecord, HandlerData*, EstablisherFrame*, ContextPointers)
        control_pc, fn_entry, ctx_addr = cpu.arg(2), cpu.arg(3), cpu.arg(4)
        regs, _rip = self.dispatcher._read_context(ctx_addr)
        est, caller_rip, caller_rsp, caller_regs, _xmm, fn, info = \
            self.dispatcher.virtual_unwind(
                control_pc, regs["rsp"], regs)
        frame = seh.Frame(index=0, rip=caller_rip, rsp=caller_rsp,
                          regs={**caller_regs, "rsp": caller_rsp},
                          establisher=est, level=0)
        addr = self.dispatcher._write_context(frame)
        self.mem.write(ctx_addr, self.mem.read(addr, 0x4D0))
        if cpu.arg(5) and info is not None:
            self.mem.write(cpu.arg(5), struct.pack(
                "<Q", self.load_base + info.handler_data_rva
                if info.handler_data_rva else 0))
        if cpu.arg(6):
            self.mem.write(cpu.arg(6), struct.pack("<Q", est))
        handler = self.load_base + info.handler_rva \
            if info is not None and info.handler_rva else 0
        cpu.set_return(handler)

    def _rtl_unwind_ex(self, cpu):
        # (TargetFrame, TargetIp, ExceptionRecord, ReturnValue,
        #  ContextRecord, HistoryTable)
        target_frame, target_ip = cpu.arg(0), cpu.arg(1)
        return_value = cpu.arg(3)
        if self._dispatch_current is not None:
            signal = self._dispatch_current[0]
            frame_index = -1
            level = -1
            regs = dict(cpu.reg)
            for frame in signal.frames:
                if frame.establisher == target_frame:
                    frame_index = frame.index
                    level = frame.level
                    regs = dict(frame.regs)
                    break
            raise seh.ExecuteHandlerSignal(
                frame_index=frame_index, target_rip=target_ip,
                regs=regs, rsp=target_frame, rax=return_value,
                level=level)
        # direct unwind from guest code: run intermediate handlers
        context, ret = self._caller_context(cpu)
        signal = seh.GuestExceptionSignal(0, seh.EXCEPTION_UNWINDING,
                                          ret, [], context)
        self.dispatcher.build_frames(signal, context, self._depth,
                                     HALT_ADDR)
        target_index = len(signal.frames) - 1
        regs = dict(cpu.reg)
        for frame in signal.frames:
            if frame.establisher == target_frame:
                target_index = frame.index
                regs = dict(frame.regs)
                break
        target = seh.ExecuteHandlerSignal(
            frame_index=target_index, target_rip=target_ip, regs=regs,
            rsp=target_frame, rax=return_value, level=-1)
        self.dispatcher.unwind_to_target(signal, target)
        raise target

    def _rtl_unwind(self, cpu):
        # legacy RtlUnwind(TargetFrame, TargetIp, ExceptionRecord,
        # ReturnValue) -- same path as RtlUnwindEx here
        self._rtl_unwind_ex(cpu)

    def run_atexit(self):
        for fn in reversed(self._atexit):
            self.call_guest(fn, [])
        self._atexit.clear()
