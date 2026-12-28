"""Windows x64 SEH / C++ exception handling for the PE guest runtime.

Implements, from the public PE/COFF and x64 unwind specifications:
  * .pdata RUNTIME_FUNCTION + .xdata UNWIND_INFO parsing (unwind codes,
    chained info, handler RVA + handler data)
  * RtlVirtualUnwind equivalent: one-frame unwind restoring nonvolatile
    registers, establisher frame, caller RIP/RSP
  * two-phase exception dispatch: search phase calling language
    handlers (guest code or host __C_specific_handler /
    __CxxFrameHandler3), unwind phase calling handlers with
    EXCEPTION_UNWINDING (finally funclets / C++ local unwind), then
    resuming at the handler target
  * __C_specific_handler scope-table semantics (__try/__except/__finally)
  * __CxxFrameHandler3 FuncInfo (magic 0x19930520/21/22) semantics:
    IP-to-state map, try-block map, handler type matching against
    ThrowInfo/CatchableTypeArray (incl. base-class adjustment),
    exception-object copy into the catch slot, local unwind destructor
    funclets, catch funclet invocation
  * __CxxFrameHandler4 FuncInfo4 (compressed format): header flags,
    variable-length unsigned fields, unwind map (no-handler / dtor-obj
    / dtor-ptr / frame-funclet entries), try-block map, catch-block
    map (flags/type/offset/handler/continuation addresses), IP-to-
    state map incl. separated-code segment lists, catch-funclet
    parent-frame recovery, /EHa catch(...) for non-C++ codes
  * vectored exception handlers and vectored continue handlers
    (Add/RemoveVectoredExceptionHandler, Add/RemoveVectoredContinue-
    Handler and the Rtl* spellings): registration order, first/last
    insertion, EXCEPTION_POINTERS argument, continue-execution with a
    possibly modified context, run once per exception before the
    frame search (continue handlers after it, at the unhandled point)

Not implemented (recorded, not faked): collided-unwind disposition
beyond continue-search, guard-page/stack-overflow recovery, BBT
basic-block-transformation flag interpretation (parsed, not acted
on).  Guest bytes are only interpreted; no host code is generated.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

# EXCEPTION_RECORD flags
EXCEPTION_NONCONTINUABLE = 0x1
EXCEPTION_UNWINDING = 0x2
EXCEPTION_EXIT_UNWIND = 0x4
EXCEPTION_STACK_INVALID = 0x8
EXCEPTION_NESTED_CALL = 0x10
EXCEPTION_TARGET_UNWIND = 0x20
EXCEPTION_COLLIDED_UNWIND = 0x40

# handler dispositions
ExceptionContinueExecution = 0
ExceptionContinueSearch = 1
ExceptionNestedException = 2
ExceptionCollidedUnwind = 3

# well-known exception codes
EXCEPTION_ACCESS_VIOLATION = 0xC0000005
EXCEPTION_BREAKPOINT = 0x80000003
EXCEPTION_ILLEGAL_INSTRUCTION = 0xC000001D
EXCEPTION_INT_DIVIDE_BY_ZERO = 0xC0000094
EXCEPTION_INT_OVERFLOW = 0xC0000095
EXCEPTION_STACK_OVERFLOW = 0xC00000FD
CPP_EXCEPTION_CODE = 0xE06D7363

REGS = ["rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi",
        "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]
MASK64 = 0xFFFFFFFFFFFFFFFF

# guest stack layout (pe_runtime): one 2 MiB region per call_guest level
STACK_BASE = 0x00007F2000000000
STACK_SIZE = 0x1000000


def stack_level(addr):
    if STACK_BASE <= addr < STACK_BASE + STACK_SIZE:
        return max(1, (STACK_BASE + STACK_SIZE - 1 - addr) // 0x200000)
    return None


def call_funclet(rt, addr, args, establisher):
    """Call a filter/finally/catch/destructor funclet, recording the
    parent establisher frame so a handler for an exception thrown
    inside the funclet can recover it (the funclet itself runs on a
    deeper call_guest stack in this runtime)."""
    rt._active_establishers.append(establisher)
    try:
        return rt.call_guest(addr, args)
    finally:
        rt._active_establishers.pop()


def effective_establisher(rt, establisher):
    if rt._active_establishers:
        parent = rt._active_establishers[-1]
        if stack_level(parent) is not None and \
                stack_level(establisher) != stack_level(parent):
            return parent
    return establisher

# UNWIND_CODE operation codes
UWOP_PUSH_NONVOL = 0
UWOP_ALLOC_LARGE = 1
UWOP_ALLOC_SMALL = 2
UWOP_SET_FPREG = 3
UWOP_SAVE_NONVOL = 4
UWOP_SAVE_NONVOL_FAR = 5
UWOP_EPILOG = 6
UWOP_SPARE_CODE = 7
UWOP_SAVE_XMM128 = 8
UWOP_SAVE_XMM128_FAR = 9
UWOP_PUSH_MACHFRAME = 10

UNW_FLAG_EHANDLER = 0x1
UNW_FLAG_UHANDLER = 0x2
UNW_FLAG_CHAININFO = 0x4


class GuestExceptionSignal(Exception):
    """An exception raised in guest code, carrying its context.

    Raised by RaiseException/_CxxThrowException import stubs and by
    call_guest converting interpreter Trap/GuestMemoryError.  The
    dispatcher state (frames built, search position, target) travels
    with the signal as it propagates through nested call_guest levels.
    """

    def __init__(self, code, flags=0, address=0, params=(), context=None):
        super().__init__(f"guest exception 0x{code:08x} at 0x{address:x}")
        self.code = code & 0xFFFFFFFF
        self.flags = flags
        self.address = address
        self.params = list(params)
        self.context = context          # {regs, rip, rsp, xmm}
        self.frames = []                # built Frame list
        self.search_pos = 0
        self.segments_done = 0
        self.target = None              # ExecuteHandlerSignal once found
        self.unhandled_reason = None
        self.vectored_done = False      # vectored handlers ran already
        self.continue_done = False      # continue handlers ran already
        self.fault_context = context    # original faulting context


class ExecuteHandlerSignal(Exception):
    """A language handler chose to execute a handler block.

    Carries the resume state plus pending actions (finally funclets,
    C++ local-unwind destructor funclets, catch funclet) that the
    dispatcher must run during the unwind phase, in frame order.
    """

    def __init__(self, frame_index, target_rip, regs, rsp, rax=None,
                 pending=(), level=0):
        super().__init__(f"execute handler at 0x{target_rip:x}")
        self.frame_index = frame_index
        self.target_rip = target_rip
        self.regs = dict(regs)
        self.rsp = rsp
        self.rax = rax
        self.pending = list(pending)    # callables(runtime) run in order
        self.pending_done = False
        self.level = level              # call_guest depth owning target


class UnhandledGuestException(Exception):
    def __init__(self, signal):
        super().__init__(
            f"unhandled guest exception 0x{signal.code:08x} "
            f"at 0x{signal.address:x}"
            + (f" ({signal.unhandled_reason})"
               if signal.unhandled_reason else ""))
        self.signal = signal
        self.code = signal.code


@dataclass
class RuntimeFunction:
    begin_rva: int
    end_rva: int
    unwind_rva: int


@dataclass
class UnwindInfo:
    version: int
    flags: int
    prolog_size: int
    frame_register: int
    frame_offset: int                   # already scaled by 16
    codes: list = field(default_factory=list)   # [(code_offset, op, info)]
    handler_rva: int = 0
    handler_data_rva: int = 0
    chained: object = None              # RuntimeFunction if CHAININFO


@dataclass
class Frame:
    index: int
    rip: int
    rsp: int
    regs: dict
    establisher: int
    level: int                          # call_guest depth owning frame
    function: object = None             # RuntimeFunction or None (leaf)
    unwind: object = None               # UnwindInfo or None
    handler_addr: int = 0
    handler_data_addr: int = 0
    caller_rip: int = 0
    caller_rsp: int = 0
    caller_regs: dict = field(default_factory=dict)
    xmm: list = field(default_factory=list)


def parse_unwind_info(read_rva, unwind_rva):
    """read_rva(rva, size) -> bytes from the mapped image."""
    raw = read_rva(unwind_rva, 4)
    if len(raw) < 4:
        return None
    version = raw[0] & 7
    flags = raw[0] >> 3
    prolog_size = raw[1]
    count = raw[2]
    frame_register = raw[3] & 0xF
    frame_offset = (raw[3] >> 4) * 16
    codes_raw = read_rva(unwind_rva + 4, count * 2)
    codes = []
    for i in range(count):
        off = codes_raw[2 * i]
        op_info = codes_raw[2 * i + 1]
        codes.append((off, op_info & 0xF, op_info >> 4))
    # handler RVA / chained function follows the code array, padded to
    # an even number of code slots
    tail_rva = unwind_rva + 4 + ((count + 1) & ~1) * 2
    info = UnwindInfo(version, flags, prolog_size, frame_register,
                      frame_offset, codes)
    if flags & UNW_FLAG_CHAININFO:
        raw = read_rva(tail_rva, 12)
        if len(raw) == 12:
            info.chained = RuntimeFunction(*struct.unpack("<III", raw))
    elif flags & (UNW_FLAG_EHANDLER | UNW_FLAG_UHANDLER):
        raw = read_rva(tail_rva, 4)
        if len(raw) == 4:
            info.handler_rva = struct.unpack("<I", raw)[0]
            info.handler_data_rva = tail_rva + 4
    return info


class ExceptionDispatcher:
    """Owns .pdata for one loaded image and runs dispatch.

    The runtime supplies: mem (cpu with read/write), image_base,
    call_guest(addr, args), alloc(size), and host-handler recognition
    (handler addresses that are import trampolines dispatch into the
    runtime's stub table, which raises ExecuteHandlerSignal for
    __C_specific_handler/__CxxFrameHandler3).
    """

    def __init__(self, runtime):
        self.rt = runtime
        self.functions = []             # sorted RuntimeFunction list
        self.missing_handlers = []      # handlers we could not serve
        self.dispatch_log = []
        # vectored handlers: [(handle, guest_addr)] in call order
        self.vectored_handlers = []
        self.continue_handlers = []
        self._next_vectored_handle = 0x1000

    # ------------------------------------------------------------ pdata
    def load_pdata(self, pe, image_base):
        self.functions = []
        exc_rva, exc_size = pe.directories[3]     # DIR_EXCEPTION
        if not exc_rva or not pe.is_64:
            return 0
        raw = pe.read_at_rva(exc_rva, exc_size)
        for i in range(0, exc_size - 11, 12):
            begin, end, unwind = struct.unpack_from("<III", raw, i)
            if begin or end:
                self.functions.append(RuntimeFunction(begin, end, unwind))
        self.functions.sort(key=lambda f: f.begin_rva)
        return len(self.functions)

    def lookup_function(self, rip):
        base = self.rt.load_base
        if not base or rip < base:
            return None
        rva = rip - base
        lo, hi = 0, len(self.functions) - 1
        found = None
        while lo <= hi:
            mid = (lo + hi) // 2
            fn = self.functions[mid]
            if rva < fn.begin_rva:
                hi = mid - 1
            elif rva >= fn.end_rva:
                lo = mid + 1
            else:
                found = fn
                break
        return found

    def _read_rva(self, rva, size):
        return self.rt.mem.read(self.rt.load_base + rva, size)

    def unwind_info_for(self, fn):
        return parse_unwind_info(self._read_rva, fn.unwind_rva)

    # ------------------------------------------------------ virtual unwind
    def virtual_unwind(self, rip, rsp, regs, xmm=None):
        """Unwind one frame.  Returns (establisher, caller_rip,
        caller_rsp, caller_regs, caller_xmm, function, unwind_info)."""
        mem = self.rt.mem
        fn = self.lookup_function(rip)
        regs = dict(regs)
        xmm = list(xmm) if xmm else [0] * 16
        if fn is None:
            # leaf / host frame: return address at [rsp]
            try:
                caller_rip = struct.unpack("<Q", mem.read(rsp, 8))[0]
            except Exception:
                caller_rip = 0
            return rsp, caller_rip, (rsp + 8) & MASK64, regs, xmm, None, None
        info = self.unwind_info_for(fn)
        establisher, caller_rip, caller_rsp = self._apply_unwind(
            fn, info, rip, rsp, regs, xmm)
        return (establisher, caller_rip, caller_rsp, regs, xmm, fn, info)

    def _apply_unwind(self, fn, info, rip, rsp, regs, xmm):
        mem = self.rt.mem
        if info is None:
            caller_rip = struct.unpack("<Q", mem.read(rsp, 8))[0]
            return rsp, caller_rip, (rsp + 8) & MASK64
        rva = rip - self.rt.load_base
        in_prolog = rva - fn.begin_rva < info.prolog_size
        if info.frame_register and not in_prolog:
            establisher = (regs[REGS[info.frame_register]]
                           - info.frame_offset) & MASK64
        else:
            establisher = rsp
        cur_rsp = establisher if info.frame_register and not in_prolog \
            else rsp
        codes = info.codes
        i = 0
        while i < len(codes):
            code_off, op, op_info = codes[i]
            if in_prolog and code_off > rva - fn.begin_rva:
                i += 1
                continue
            if op == UWOP_PUSH_NONVOL:
                regs[REGS[op_info]] = struct.unpack(
                    "<Q", mem.read(cur_rsp, 8))[0]
                cur_rsp = (cur_rsp + 8) & MASK64
            elif op == UWOP_ALLOC_LARGE:
                if op_info == 0:
                    size = codes[i + 1][0] | (codes[i + 1][1] << 8) \
                        | (codes[i + 1][2] << 12)
                    # next slot is a raw u16: offset | op<<8 | info<<12
                    size = size * 8
                    i += 1
                else:
                    lo = codes[i + 1][0] | (codes[i + 1][1] << 8) \
                        | (codes[i + 1][2] << 12)
                    hi = codes[i + 2][0] | (codes[i + 2][1] << 8) \
                        | (codes[i + 2][2] << 12)
                    size = lo | (hi << 16)
                    i += 2
                cur_rsp = (cur_rsp + size) & MASK64
            elif op == UWOP_ALLOC_SMALL:
                cur_rsp = (cur_rsp + (op_info + 1) * 8) & MASK64
            elif op == UWOP_SET_FPREG:
                cur_rsp = establisher
            elif op in (UWOP_SAVE_NONVOL, UWOP_SAVE_NONVOL_FAR):
                if op == UWOP_SAVE_NONVOL:
                    off = (codes[i + 1][0] | (codes[i + 1][1] << 8)
                           | (codes[i + 1][2] << 12)) * 8
                    i += 1
                else:
                    lo = codes[i + 1][0] | (codes[i + 1][1] << 8) \
                        | (codes[i + 1][2] << 12)
                    hi = codes[i + 2][0] | (codes[i + 2][1] << 8) \
                        | (codes[i + 2][2] << 12)
                    off = lo | (hi << 16)
                    i += 2
                regs[REGS[op_info]] = struct.unpack(
                    "<Q", mem.read((establisher + off) & MASK64, 8))[0]
            elif op in (UWOP_SAVE_XMM128, UWOP_SAVE_XMM128_FAR):
                if op == UWOP_SAVE_XMM128:
                    off = (codes[i + 1][0] | (codes[i + 1][1] << 8)
                           | (codes[i + 1][2] << 12)) * 8
                    i += 1
                else:
                    lo = codes[i + 1][0] | (codes[i + 1][1] << 8) \
                        | (codes[i + 1][2] << 12)
                    hi = codes[i + 2][0] | (codes[i + 2][1] << 8) \
                        | (codes[i + 2][2] << 12)
                    off = lo | (hi << 16)
                    i += 2
                if op_info < len(xmm):
                    xmm[op_info] = int.from_bytes(
                        mem.read((establisher + off) & MASK64, 16),
                        "little")
            elif op == UWOP_PUSH_MACHFRAME:
                # [rsp]=error code?, rip, cs, eflags, rsp, ss
                base = cur_rsp + (8 if op_info else 0)
                mach_rip = struct.unpack(
                    "<Q", mem.read(base, 8))[0]
                mach_rsp = struct.unpack(
                    "<Q", mem.read(base + 24, 8))[0]
                regs["rsp"] = mach_rsp
                return establisher, mach_rip, mach_rsp
            # UWOP_EPILOG / SPARE: no register effect in this model
            i += 1
        if info.chained is not None:
            chained_info = self.unwind_info_for(info.chained)
            _est, caller_rip, caller_rsp = self._apply_unwind(
                info.chained, chained_info, rip, cur_rsp, regs, xmm)
            return establisher, caller_rip, caller_rsp
        caller_rip = struct.unpack("<Q", mem.read(cur_rsp, 8))[0]
        return establisher, caller_rip, (cur_rsp + 8) & MASK64

    # ------------------------------------------------------------ frames
    def build_frames(self, signal, context, level, halt_addr):
        """Append frames for one call_guest segment to signal.frames."""
        rip = context["rip"]
        rsp = context["rsp"]
        regs = dict(context["regs"])
        xmm = list(context.get("xmm") or [0] * 16)
        seen = set()
        for _ in range(512):
            if rip in (0, halt_addr) or (rip, rsp) in seen:
                break
            seen.add((rip, rsp))
            frame = Frame(index=len(signal.frames), rip=rip, rsp=rsp,
                          regs=dict(regs), establisher=rsp, level=level,
                          xmm=list(xmm))
            try:
                (est, caller_rip, caller_rsp, caller_regs, caller_xmm,
                 fn, info) = self.virtual_unwind(rip, rsp, regs, xmm)
            except Exception:
                break
            frame.establisher = est
            # a frame belongs to the call_guest level whose stack
            # region holds its establisher (e.g. a catch funclet runs
            # on a deeper stack but its parent frame is shallower)
            lvl = stack_level(est)
            if lvl is not None:
                frame.level = lvl
            frame.function = fn
            frame.unwind = info
            frame.caller_rip = caller_rip
            frame.caller_rsp = caller_rsp
            frame.caller_regs = caller_regs
            if info is not None and info.handler_rva:
                frame.handler_addr = self.rt.load_base + info.handler_rva
                frame.handler_data_addr = \
                    self.rt.load_base + info.handler_data_rva
            signal.frames.append(frame)
            if caller_rip in (0, halt_addr):
                break
            rip, rsp, regs, xmm = caller_rip, caller_rsp, caller_regs, \
                caller_xmm
        return signal.frames

    # ------------------------------------------------------- guest records
    def _write_exception_record(self, signal, flags_override=None):
        addr = self.rt.alloc(0x98, 16)
        flags = signal.flags if flags_override is None else flags_override
        rec = bytearray(0x98)
        struct.pack_into("<I", rec, 0, signal.code)
        struct.pack_into("<I", rec, 4, flags)
        struct.pack_into("<Q", rec, 8, 0)                # next record
        struct.pack_into("<Q", rec, 16, signal.address)
        params = signal.params[:15]
        struct.pack_into("<I", rec, 24, len(params))
        for i, p in enumerate(params):
            struct.pack_into("<Q", rec, 32 + 8 * i, p & MASK64)
        self.rt.mem.write(addr, bytes(rec))
        return addr

    def _write_context(self, frame):
        addr = self.rt.alloc(0x4D0, 16)
        ctx = bytearray(0x4D0)
        struct.pack_into("<I", ctx, 0x30, 0x10000B)      # CONTEXT_AMD64|...
        struct.pack_into("<I", ctx, 0x34, self.rt.cpu.mxcsr)
        offsets = {"rax": 0x78, "rcx": 0x80, "rdx": 0x88, "rbx": 0x90,
                   "rsp": 0x98, "rbp": 0xA0, "rsi": 0xA8, "rdi": 0xB0,
                   "r8": 0xB8, "r9": 0xC0, "r10": 0xC8, "r11": 0xD0,
                   "r12": 0xD8, "r13": 0xE0, "r14": 0xE8, "r15": 0xF0}
        for name, off in offsets.items():
            struct.pack_into("<Q", ctx, off, frame.regs.get(name, 0)
                             & MASK64)
        struct.pack_into("<Q", ctx, 0xF8, frame.rip)
        for i, v in enumerate(frame.xmm[:16]):
            ctx[0x1A0 + i * 16:0x1B0 + i * 16] = \
                (v & ((1 << 128) - 1)).to_bytes(16, "little")
        self.rt.mem.write(addr, bytes(ctx))
        return addr

    def _read_context(self, addr):
        raw = self.rt.mem.read(addr, 0x100)
        offsets = {"rax": 0x78, "rcx": 0x80, "rdx": 0x88, "rbx": 0x90,
                   "rsp": 0x98, "rbp": 0xA0, "rsi": 0xA8, "rdi": 0xB0,
                   "r8": 0xB8, "r9": 0xC0, "r10": 0xC8, "r11": 0xD0,
                   "r12": 0xD8, "r13": 0xE0, "r14": 0xE8, "r15": 0xF0}
        regs = {name: struct.unpack_from("<Q", raw, off)[0]
                for name, off in offsets.items()}
        rip = struct.unpack_from("<Q", raw, 0xF8)[0]
        return regs, rip

    def _write_dispatcher_context(self, frame, context_addr,
                                  exception_record_addr):
        addr = self.rt.alloc(0x50, 16)
        dc = bytearray(0x50)
        struct.pack_into("<Q", dc, 0x00, frame.rip)          # ControlPc
        struct.pack_into("<Q", dc, 0x08, self.rt.load_base)  # ImageBase
        fn_addr = 0
        if frame.function is not None:
            fn_addr = self.rt.alloc(12, 16)
            self.rt.mem.write(fn_addr, struct.pack(
                "<III", frame.function.begin_rva, frame.function.end_rva,
                frame.function.unwind_rva))
        struct.pack_into("<Q", dc, 0x10, fn_addr)            # FunctionEntry
        struct.pack_into("<Q", dc, 0x18, frame.establisher)
        struct.pack_into("<Q", dc, 0x20, 0)                  # TargetIp
        struct.pack_into("<Q", dc, 0x28, context_addr)
        struct.pack_into("<Q", dc, 0x30, frame.handler_addr)
        struct.pack_into("<Q", dc, 0x38, frame.handler_data_addr)
        struct.pack_into("<Q", dc, 0x40, 0)                  # HistoryTable
        struct.pack_into("<I", dc, 0x48, 0)                  # ScopeIndex
        self.rt.mem.write(addr, bytes(dc))
        return addr

    # ------------------------------------------------- vectored handlers
    def add_vectored_handler(self, first, addr, continue_handler=False):
        """AddVectoredExceptionHandler(First, Handler) -> handle.
        First != 0 inserts at the head of the call list."""
        if not addr:
            return 0
        handle = self._next_vectored_handle
        self._next_vectored_handle += 0x10
        lst = self.continue_handlers if continue_handler \
            else self.vectored_handlers
        if first:
            lst.insert(0, (handle, addr))
        else:
            lst.append((handle, addr))
        return handle

    def remove_vectored_handler(self, handle, continue_handler=False):
        lst = self.continue_handlers if continue_handler \
            else self.vectored_handlers
        for i, (h, _addr) in enumerate(lst):
            if h == handle:
                del lst[i]
                return 1
        return 0

    def run_vectored_handlers(self, signal, level,
                              continue_handler=False):
        """Call each registered handler with an EXCEPTION_POINTERS*.
        Returns a ('continue', regs, rip, level) tuple when a handler
        returns EXCEPTION_CONTINUE_EXECUTION (-1), else None.  Runs
        at most once per exception signal."""
        if continue_handler:
            if signal.continue_done:
                return None
            signal.continue_done = True
            handlers = list(self.continue_handlers)
        else:
            if signal.vectored_done:
                return None
            signal.vectored_done = True
            handlers = list(self.vectored_handlers)
        if not handlers or signal.fault_context is None:
            return None
        rt = self.rt
        ctx = signal.fault_context
        frame = Frame(index=-1, rip=ctx["rip"], rsp=ctx["rsp"],
                      regs=dict(ctx["regs"]), establisher=ctx["rsp"],
                      level=level, xmm=list(ctx.get("xmm") or [0] * 16))
        for handle, addr in handlers:
            rec = self._write_exception_record(signal)
            ctx_addr = self._write_context(frame)
            pointers = rt.alloc(16, 16)
            rt.mem.write(pointers, struct.pack("<QQ", rec, ctx_addr))
            result = rt.call_guest(addr, [pointers]) & 0xFFFFFFFF
            result = result - (1 << 32) if result >> 31 else result
            self.dispatch_log.append(
                (signal.code, addr,
                 "vectored-continue" if continue_handler
                 else "vectored", result))
            if result == -1:            # EXCEPTION_CONTINUE_EXECUTION
                if signal.flags & EXCEPTION_NONCONTINUABLE:
                    signal.unhandled_reason = \
                        "vectored continue-execution on " \
                        "noncontinuable exception"
                    return None
                regs, rip = self._read_context(ctx_addr)
                return ("continue", regs, rip, level)
            # EXCEPTION_CONTINUE_SEARCH (0) or anything else: next
        return None

    # ------------------------------------------------------------ dispatch
    def dispatch_search(self, signal):
        """Search phase over frames built so far.  Returns an
        ExecuteHandlerSignal target, a ('continue', regs, rip) tuple,
        or None when no handler in the searched frames handled it."""
        rt = self.rt
        while signal.search_pos < len(signal.frames):
            frame = signal.frames[signal.search_pos]
            signal.search_pos += 1
            if not frame.handler_addr:
                continue
            if not (frame.unwind.flags & UNW_FLAG_EHANDLER):
                continue
            rec = self._write_exception_record(signal)
            ctx_addr = self._write_context(frame)
            dc_addr = self._write_dispatcher_context(frame, ctx_addr, rec)
            # stash for host handlers (__C_specific_handler etc.)
            rt._dispatch_current = (signal, frame, rec, ctx_addr, dc_addr)
            try:
                disposition = rt.call_guest(
                    frame.handler_addr,
                    [rec, frame.establisher, ctx_addr, dc_addr])
            except ExecuteHandlerSignal as target:
                if target.frame_index is None or target.frame_index < 0:
                    target.frame_index = frame.index
                if target.level is None or target.level < 0:
                    target.level = frame.level
                self.dispatch_log.append(
                    (signal.code, frame.rip, "execute-handler"))
                return target
            finally:
                rt._dispatch_current = None
            disposition &= 0xFFFFFFFF
            if disposition == ExceptionContinueExecution:
                if signal.flags & EXCEPTION_NONCONTINUABLE:
                    signal.unhandled_reason = \
                        "continue-execution on noncontinuable exception"
                    return None
                regs, rip = self._read_context(ctx_addr)
                self.dispatch_log.append(
                    (signal.code, frame.rip, "continue-execution"))
                return ("continue", regs, rip, frame.level)
            if disposition == ExceptionCollidedUnwind:
                # recorded; treated as continue-search (see module doc)
                self.dispatch_log.append(
                    (signal.code, frame.rip, "collided-unwind"))
                continue
            # ContinueSearch / NestedException: keep searching
        return None

    def unwind_to_target(self, signal, target):
        """Unwind phase: handlers of frames above the target get
        EXCEPTION_UNWINDING; then the target's pending actions run."""
        rt = self.rt
        for frame in signal.frames[:target.frame_index]:
            if not frame.handler_addr:
                continue
            if not (frame.unwind.flags & UNW_FLAG_UHANDLER):
                continue
            rec = self._write_exception_record(
                signal, signal.flags | EXCEPTION_UNWINDING)
            ctx_addr = self._write_context(frame)
            dc_addr = self._write_dispatcher_context(frame, ctx_addr, rec)
            rt._dispatch_current = (signal, frame, rec, ctx_addr, dc_addr)
            try:
                rt.call_guest(frame.handler_addr,
                              [rec, frame.establisher, ctx_addr, dc_addr])
            except ExecuteHandlerSignal:
                # a handler redirecting during unwind: recorded, the
                # original target still wins in this model
                self.dispatch_log.append(
                    (signal.code, frame.rip, "unwind-redirect-ignored"))
            finally:
                rt._dispatch_current = None
        for action in target.pending:
            action(rt)
        target.pending_done = True
        return target


# ----------------------------------------------------------------------
# __C_specific_handler scope-table semantics
# ----------------------------------------------------------------------
def c_specific_handler(rt, cpu):
    """Host __C_specific_handler(ExceptionRecord, EstablisherFrame,
    ContextRecord, DispatcherContext).

    Scope table (handler data): u32 count, then entries of
    {u32 begin_rva, u32 end_rva, u32 handler_rva, u32 jump_rva}.
    handler_rva == 1: execute handler; == 0xFFFFFFFF: continue
    execution; jump_rva == 0: finally funclet at handler_rva;
    otherwise handler_rva is a filter funclet returning
    1 / -1 / 0.
    """
    rec_addr, establisher, ctx_addr, dc_addr = (cpu.arg(i)
                                                for i in range(4))
    mem = rt.mem
    code, flags = struct.unpack("<II", mem.read(rec_addr, 8))
    control_pc = struct.unpack("<Q", mem.read(dc_addr, 8))[0]
    handler_data = struct.unpack("<Q", mem.read(dc_addr + 0x38, 8))[0]
    image_base = struct.unpack("<Q", mem.read(dc_addr + 8, 8))[0] \
        or rt.load_base
    count = struct.unpack("<I", mem.read(handler_data, 4))[0]
    entries = []
    for i in range(min(count, 4096)):
        begin, end, handler, jump = struct.unpack(
            "<IIII", mem.read(handler_data + 4 + i * 16, 16))
        entries.append((begin, end, handler, jump))
    establisher = effective_establisher(rt, establisher)
    pc_rva = control_pc - image_base
    covering = [e for e in entries if e[0] <= pc_rva < e[1]]

    if flags & (EXCEPTION_UNWINDING | EXCEPTION_EXIT_UNWIND):
        for begin, end, handler, jump in covering:
            if jump == 0 and handler not in (0, 1, 0xFFFFFFFF):
                # finally funclet: rdx = establisher frame
                call_funclet(rt, image_base + handler,
                             [0, establisher], establisher)
        cpu.set_return(ExceptionContinueSearch)
        return

    for begin, end, handler, jump in covering:
        if jump == 0:
            continue
        if handler == 1:
            decision = 1
        elif handler == 0xFFFFFFFF:
            decision = -1
        elif handler == 0:
            continue
        else:
            # filter funclet(rcx = EXCEPTION_POINTERS*, rdx = establisher)
            pointers = rt.alloc(16, 16)
            mem.write(pointers, struct.pack("<QQ", rec_addr, ctx_addr))
            result = call_funclet(rt, image_base + handler,
                                  [pointers, establisher], establisher)
            decision = result - (1 << 64) if result >> 63 else result
            decision = struct.unpack(
                "<i", struct.pack("<I", decision & 0xFFFFFFFF))[0]
        if decision == 1:
            signal_frame = rt._dispatch_current[1] \
                if getattr(rt, "_dispatch_current", None) else None
            regs = dict(signal_frame.regs) if signal_frame else \
                dict(cpu.reg)
            # finally funclets whose scope is inside the chosen
            # __except scope run before the handler block; a finally
            # scope enclosing the __except does not
            pending_finally = [
                h for (b, e, h, j) in covering
                if j == 0 and h not in (0, 1, 0xFFFFFFFF)
                and begin <= b and e <= end]
            pending = []
            for fin in pending_finally:
                def make_finally(fin=fin, est=establisher):
                    def run(rt_):
                        call_funclet(rt_, image_base + fin, [0, est], est)
                    return run
                pending.append(make_finally())
            raise ExecuteHandlerSignal(
                frame_index=signal_frame.index if signal_frame else -1,
                target_rip=image_base + jump,
                regs=regs, rsp=establisher, rax=code,
                pending=pending,
                level=stack_level(establisher) or
                (signal_frame.level if signal_frame else -1))
        if decision == -1:
            cpu.set_return(ExceptionContinueExecution)
            return
        # decision == 0: keep searching outer scopes / frames; finally
        # funclets inside a rejected scope do not run yet (they run if
        # an outer handler executes, via the unwind phase)
    cpu.set_return(ExceptionContinueSearch)


# ----------------------------------------------------------------------
# __CxxFrameHandler3 FuncInfo semantics
# ----------------------------------------------------------------------
def _read_u32(mem, addr):
    return struct.unpack("<I", mem.read(addr, 4))[0]


def _read_i32(mem, addr):
    return struct.unpack("<i", mem.read(addr, 4))[0]


class CxxFuncInfo:
    def __init__(self, rt, handler_data_addr):
        mem = rt.mem
        base = rt.load_base
        self.magic = _read_u32(mem, handler_data_addr)
        self.max_state = _read_i32(mem, handler_data_addr + 4)
        self.disp_unwind_map = _read_i32(mem, handler_data_addr + 8)
        self.n_try_blocks = _read_i32(mem, handler_data_addr + 12)
        self.disp_try_block_map = _read_i32(mem, handler_data_addr + 16)
        self.n_ip_map = _read_i32(mem, handler_data_addr + 20)
        self.disp_ip_map = _read_i32(mem, handler_data_addr + 24)
        self.unwind_map = []
        if self.disp_unwind_map:
            addr = base + self.disp_unwind_map
            for i in range(max(self.max_state, 0)):
                to_state = _read_i32(mem, addr + i * 8)
                action = _read_u32(mem, addr + i * 8 + 4)
                self.unwind_map.append((to_state, action))
        self.try_blocks = []
        if self.disp_try_block_map:
            addr = base + self.disp_try_block_map
            for i in range(max(self.n_try_blocks, 0)):
                try_low, try_high, catch_high, n_catches, disp_handlers = \
                    struct.unpack("<iiiII", mem.read(addr + i * 20, 20))
                handlers = []
                if disp_handlers:
                    haddr = base + disp_handlers
                    for j in range(n_catches):
                        adjectives, disp_type, disp_catch_obj, \
                            disp_handler, disp_frame = struct.unpack(
                                "<IIiiI", mem.read(haddr + j * 20, 20))
                        handlers.append({
                            "adjectives": adjectives,
                            "disp_type": disp_type,
                            "disp_catch_obj": disp_catch_obj,
                            "disp_handler": disp_handler,
                            "disp_frame": disp_frame,
                        })
                self.try_blocks.append({
                    "try_low": try_low, "try_high": try_high,
                    "catch_high": catch_high, "handlers": handlers,
                })
        self.ip_map = []
        if self.disp_ip_map:
            addr = base + self.disp_ip_map
            for i in range(max(self.n_ip_map, 0)):
                ip, state = struct.unpack(
                    "<Ii", mem.read(addr + i * 8, 8))
                self.ip_map.append((ip, state))

    def state_for_ip(self, pc_rva):
        state = -1
        for ip, st in self.ip_map:
            if pc_rva >= ip:
                state = st
            else:
                break
        return state


def _type_name(rt, type_desc_addr):
    if not type_desc_addr:
        return None
    raw = rt.mem.read(type_desc_addr + 16, 512)
    return raw.split(b"\0")[0].decode("ascii", "replace")


def _parse_throw_info(rt, throw_info_addr):
    mem, base = rt.mem, rt.load_base
    attributes = _read_u32(mem, throw_info_addr)
    disp_unwind_fn = _read_u32(mem, throw_info_addr + 4)
    disp_catchable_array = _read_u32(mem, throw_info_addr + 12)
    catchables = []
    if disp_catchable_array:
        addr = base + disp_catchable_array
        count = _read_i32(mem, addr)
        for i in range(max(count, 0)):
            disp = _read_u32(mem, addr + 4 + i * 4)
            if not disp:
                continue
            caddr = base + disp
            properties = _read_u32(mem, caddr)
            disp_type = _read_u32(mem, caddr + 4)
            mdisp, pdisp, vdisp = struct.unpack(
                "<iii", mem.read(caddr + 8, 12))
            size_or_offset = _read_i32(mem, caddr + 20)
            disp_copy_fn = _read_u32(mem, caddr + 24)
            catchables.append({
                "properties": properties,
                "type_name": _type_name(rt, base + disp_type)
                if disp_type else None,
                "mdisp": mdisp, "pdisp": pdisp, "vdisp": vdisp,
                "size": size_or_offset,
                "copy_fn": base + disp_copy_fn if disp_copy_fn else 0,
            })
    return {"attributes": attributes,
            "unwind_fn": base + disp_unwind_fn if disp_unwind_fn else 0,
            "catchables": catchables}


def _adjust_object(rt, obj_addr, catchable):
    addr = obj_addr + catchable["mdisp"]
    if catchable["pdisp"] >= 0:
        # virtual base: vbtable pointer at obj+pdisp, offset at +vdisp
        vbtable = struct.unpack(
            "<Q", rt.mem.read(obj_addr + catchable["pdisp"], 8))[0]
        off = _read_i32(rt.mem, vbtable + catchable["vdisp"])
        addr = obj_addr + catchable["pdisp"] + off
    return addr & MASK64


def cxx_frame_handler3(rt, cpu):
    """Host __CxxFrameHandler3(ExceptionRecord, EstablisherFrame,
    ContextRecord, DispatcherContext)."""
    rec_addr, establisher, ctx_addr, dc_addr = (cpu.arg(i)
                                                for i in range(4))
    mem = rt.mem
    code, flags = struct.unpack("<II", mem.read(rec_addr, 8))
    control_pc = struct.unpack("<Q", mem.read(dc_addr, 8))[0]
    handler_data = struct.unpack("<Q", mem.read(dc_addr + 0x38, 8))[0]
    base = rt.load_base
    establisher = effective_establisher(rt, establisher)
    if code != CPP_EXCEPTION_CODE:
        cpu.set_return(ExceptionContinueSearch)
        return
    # x64 handler data is the RVA of the FuncInfo structure (some
    # producers inline it; accept both)
    first = _read_u32(mem, handler_data)
    if first in (0x19930520, 0x19930521, 0x19930522):
        func_info_addr = handler_data
    else:
        func_info_addr = base + first
    func_info = CxxFuncInfo(rt, func_info_addr)
    if func_info.magic not in (0x19930520, 0x19930521, 0x19930522):
        rt.dispatcher.missing_handlers.append(
            f"FuncInfo magic 0x{func_info.magic:08x}")
        cpu.set_return(ExceptionContinueSearch)
        return
    state = func_info.state_for_ip(control_pc - base)

    def local_unwind_actions(from_state, to_state):
        actions = []
        st = from_state
        guard = 0
        while st > to_state and st >= 0 and guard < 10000:
            guard += 1
            if st >= len(func_info.unwind_map):
                break
            next_state, action_rva = func_info.unwind_map[st]
            if action_rva:
                def make(action_rva=action_rva, est=establisher):
                    def run(rt_):
                        call_funclet(rt_, base + action_rva, [0, est], est)
                    return run
                actions.append(make())
            if next_state >= st:
                break
            st = next_state
        return actions

    if flags & (EXCEPTION_UNWINDING | EXCEPTION_EXIT_UNWIND):
        for action in local_unwind_actions(state, -1):
            action(rt)
        cpu.set_return(ExceptionContinueSearch)
        return

    params = [struct.unpack("<Q", mem.read(rec_addr + 32 + 8 * i, 8))[0]
              for i in range(4)]
    _magic, obj_addr, throw_info_addr = params[0], params[1], params[2]
    if not throw_info_addr:
        cpu.set_return(ExceptionContinueSearch)
        return
    throw_info = _parse_throw_info(rt, throw_info_addr)

    for tb in func_info.try_blocks:
        if not (tb["try_low"] <= state <= tb["try_high"]):
            continue
        for handler in tb["handlers"]:
            adjectives = handler["adjectives"]
            is_ellipsis = bool(adjectives & 0x40) or \
                handler["disp_type"] == 0
            catch_name = _type_name(rt, base + handler["disp_type"]) \
                if handler["disp_type"] else None
            matched = None
            if is_ellipsis:
                matched = throw_info["catchables"][0] \
                    if throw_info["catchables"] else None
            else:
                for catchable in throw_info["catchables"]:
                    if catchable["type_name"] == catch_name:
                        matched = catchable
                        break
            if matched is None and not is_ellipsis:
                continue
            # catch found: build pending actions (local unwind to the
            # try-low state, exception-object copy, catch funclet)
            signal_frame = rt._dispatch_current[1] \
                if getattr(rt, "_dispatch_current", None) else None
            pending = local_unwind_actions(state, tb["try_low"] - 1)
            catch_slot = establisher + handler["disp_catch_obj"]
            is_reference = bool(adjectives & 0x08)

            def make_catch(matched=matched, handler=handler,
                           catch_slot=catch_slot, obj_addr=obj_addr,
                           is_reference=is_reference,
                           is_ellipsis=is_ellipsis):
                def run(rt_):
                    if matched is not None and not is_ellipsis:
                        adjusted = _adjust_object(rt_, obj_addr, matched)
                        if is_reference:
                            rt_.mem.write(catch_slot,
                                          struct.pack("<Q", adjusted))
                        elif matched["copy_fn"]:
                            rt_.call_guest(matched["copy_fn"],
                                           [catch_slot, adjusted])
                        elif matched["size"] > 0:
                            rt_.mem.write(
                                catch_slot,
                                rt_.mem.read(adjusted, matched["size"]))
                    # current exception stays visible for rethrow
                    # during the whole catch block; the runtime pops
                    # it when the owning call_guest level returns
                    level = signal_frame.level if signal_frame else 0
                    rt_._cxx_exception_stack.append(
                        (obj_addr, throw_info_addr, level))
                    resume = call_funclet(
                        rt_, base + handler["disp_handler"],
                        [0, establisher], establisher)
                    # catch funclet returns the resume address in rax;
                    # stash it for the dispatcher target
                    rt_._cxx_resume_addr = resume
                return run
            pending.append(make_catch())
            regs = dict(signal_frame.regs) if signal_frame else \
                dict(cpu.reg)
            # target_rip is filled in after the catch funclet runs;
            # use a placeholder the runtime resolves via _cxx_resume_addr
            raise ExecuteHandlerSignal(
                frame_index=signal_frame.index if signal_frame else -1,
                target_rip=0, regs=regs, rsp=establisher, rax=None,
                pending=pending,
                level=stack_level(establisher) or
                (signal_frame.level if signal_frame else -1))
    cpu.set_return(ExceptionContinueSearch)


# ----------------------------------------------------------------------
# __CxxFrameHandler4 FuncInfo4 (compressed) semantics
#
# The UNWIND_INFO handler data is the FuncInfo4 record itself: one
# header byte, then the fields the header flags select.  Counts,
# levels and offsets are variable-length unsigned integers tagged by
# the low bits of the first byte (bit0=0: 1 byte, value>>1; 01: 2
# bytes; 011: 3; 0111: 4; 01111: 5 for full 32-bit values).  Map
# fields are RVAs; each map starts with a compressed entry count.
# IP-to-state entries are (function-relative IP, state+1); unwind-map
# entry i destroys the object of state i and chains to state i-1;
# try-block entries are (start, end, catch) levels plus the RVA of a
# catch-block map whose entries carry a header byte selecting the
# optional fields.  This is implemented from the public format
# description and verified against hand-encoded tables (no MSVC
# binary was available in this environment).
# ----------------------------------------------------------------------
FH4_IS_CATCH = 0x01
FH4_IS_SEPARATED = 0x02
FH4_BBT = 0x04
FH4_UNWIND_MAP = 0x08
FH4_TRYBLOCK_MAP = 0x10
FH4_EHS = 0x20
FH4_NO_EXCEPT = 0x40

FH4_UNWIND_NO_HANDLER = 0
FH4_UNWIND_DTOR_OBJ = 1
FH4_UNWIND_DTOR_PTR = 2
FH4_UNWIND_FRAME = 3


class _FH4Reader:
    """Cursor over guest memory for compressed FuncInfo4 fields."""

    def __init__(self, rt, addr):
        self.rt = rt
        self.addr = addr

    def byte(self):
        v = self.rt.mem.read(self.addr, 1)[0]
        self.addr += 1
        return v

    def rva(self):
        v = _read_u32(self.rt.mem, self.addr)
        self.addr += 4
        return v

    def uint(self):
        first = self.byte()
        if not first & 1:
            return first >> 1
        if first & 3 == 1:
            return (first >> 2) | (self.byte() << 6)
        if first & 7 == 3:
            return (first >> 3) | (self.byte() << 5) \
                | (self.byte() << 13)
        if first & 15 == 7:
            return (first >> 4) | (self.byte() << 4) \
                | (self.byte() << 12) | (self.byte() << 20)
        # 01111 tag: 5-byte form for full 32-bit values
        return (first >> 5) | (self.byte() << 3) \
            | (self.byte() << 11) | (self.byte() << 19) \
            | (self.byte() << 27)


class CxxFuncInfo4:
    """Parsed FuncInfo4 record (see the format notes above)."""

    def __init__(self, rt, handler_data_addr, func_begin_rva=0):
        base = rt.load_base
        r = _FH4Reader(rt, handler_data_addr)
        self.header = r.byte()
        self.bbt_flags = r.uint() if self.header & FH4_BBT else 0
        self.unwind_map = []
        if self.header & FH4_UNWIND_MAP:
            mr = _FH4Reader(rt, base + r.rva())
            for _ in range(mr.uint()):
                self.unwind_map.append(self._read_unwind_entry(mr))
        self.try_blocks = []
        if self.header & FH4_TRYBLOCK_MAP:
            mr = _FH4Reader(rt, base + r.rva())
            for _ in range(mr.uint()):
                start = mr.uint()
                end = mr.uint()
                catch_level = mr.uint() - 1
                handlers = self._read_catch_blocks(
                    rt, base + mr.rva(), func_begin_rva)
                self.try_blocks.append({
                    "try_low": start, "try_high": end,
                    "catch_level": catch_level, "handlers": handlers})
        ip_map_rva = r.rva()
        if self.header & FH4_IS_SEPARATED:
            ip_map_rva = self._separated_ip_map(rt, base + ip_map_rva,
                                                func_begin_rva)
        self.ip_map = []
        if ip_map_rva:
            mr = _FH4Reader(rt, base + ip_map_rva)
            for _ in range(mr.uint()):
                ip = mr.uint()
                state = mr.uint() - 1
                self.ip_map.append((ip, state))
        # catch funclets: offset of the parent establisher slot
        self.frame_offset = r.uint() \
            if self.header & FH4_IS_CATCH else None

    @staticmethod
    def _read_unwind_entry(mr):
        packed = mr.uint()
        kind = packed & 3
        entry = {"kind": kind, "prev_delta": packed >> 2,
                 "handler_rva": 0, "object_offset": 0}
        if kind in (FH4_UNWIND_DTOR_OBJ, FH4_UNWIND_DTOR_PTR,
                    FH4_UNWIND_FRAME):
            entry["handler_rva"] = mr.rva()
        if kind in (FH4_UNWIND_DTOR_OBJ, FH4_UNWIND_DTOR_PTR):
            entry["object_offset"] = mr.uint()
        return entry

    @staticmethod
    def _separated_ip_map(rt, addr, func_begin_rva):
        """Separated code: list of {function RVA, IP-map RVA} pairs
        terminated by a zero function RVA."""
        for i in range(4096):
            func_rva = _read_u32(rt.mem, addr + i * 8)
            if not func_rva:
                return 0
            if func_rva == func_begin_rva:
                return _read_u32(rt.mem, addr + i * 8 + 4)
        return 0

    def _read_catch_blocks(self, rt, addr, func_begin_rva):
        base = rt.load_base
        mr = _FH4Reader(rt, addr)
        handlers = []
        for _ in range(mr.uint()):
            header = mr.byte()
            entry = {"header": header, "adjectives": 0,
                     "disp_type": 0, "disp_catch_obj": 0,
                     "disp_handler": 0, "ret_addrs": []}
            if header & 0x01:                     # adjectives follow
                entry["adjectives"] = mr.uint()
            if header & 0x02:                     # type descriptor RVA
                entry["disp_type"] = mr.rva()
            if header & 0x04:                     # catch object offset
                entry["disp_catch_obj"] = mr.uint()
            entry["disp_handler"] = mr.rva()      # catch funclet RVA
            cont = (header >> 4) & 3              # continuation addrs
            for _ in range(cont if cont < 3 else 0):
                if header & 0x08:                 # separated: plain RVA
                    entry["ret_addrs"].append(mr.rva())
                else:                             # func-relative offset
                    entry["ret_addrs"].append(
                        func_begin_rva + mr.uint())
            handlers.append(entry)
        return handlers

    def state_for_ip(self, ip_offset):
        state = -1
        for ip, st in self.ip_map:
            if ip_offset >= ip:
                state = st
            else:
                break
        return state


def cxx_frame_handler4(rt, cpu):
    """Host __CxxFrameHandler4(ExceptionRecord, EstablisherFrame,
    ContextRecord, DispatcherContext)."""
    rec_addr, establisher, ctx_addr, dc_addr = (cpu.arg(i)
                                                for i in range(4))
    mem = rt.mem
    code, flags = struct.unpack("<II", mem.read(rec_addr, 8))
    control_pc = struct.unpack("<Q", mem.read(dc_addr, 8))[0]
    handler_data = struct.unpack("<Q", mem.read(dc_addr + 0x38, 8))[0]
    base = rt.load_base
    func_entry_addr = struct.unpack("<Q", mem.read(dc_addr + 0x10, 8))[0]
    func_begin_rva = _read_u32(mem, func_entry_addr) \
        if func_entry_addr else 0
    establisher = effective_establisher(rt, establisher)
    info = CxxFuncInfo4(rt, handler_data, func_begin_rva)
    if info.header & FH4_IS_CATCH and info.frame_offset is not None:
        # nested exception inside a catch funclet: the parent
        # establisher is stored in the funclet frame
        try:
            parent = struct.unpack(
                "<Q", mem.read(establisher + info.frame_offset, 8))[0]
            if parent:
                establisher = parent
        except Exception:
            pass
    state = info.state_for_ip(control_pc - base - func_begin_rva)

    def local_unwind_actions(from_state, to_state):
        actions = []
        for st in range(from_state, to_state, -1):
            if not 0 <= st < len(info.unwind_map):
                continue
            entry = info.unwind_map[st]
            if entry["kind"] == FH4_UNWIND_NO_HANDLER \
                    or not entry["handler_rva"]:
                continue

            def make(entry=entry, est=establisher):
                def run(rt_):
                    handler = base + entry["handler_rva"]
                    if entry["kind"] == FH4_UNWIND_FRAME:
                        call_funclet(rt_, handler, [0, est], est)
                    elif entry["kind"] == FH4_UNWIND_DTOR_PTR:
                        obj = struct.unpack("<Q", rt_.mem.read(
                            est + entry["object_offset"], 8))[0]
                        if obj:
                            rt_.call_guest(handler, [obj, est])
                    else:                 # DTOR_OBJ: this = frame+off
                        rt_.call_guest(
                            handler,
                            [est + entry["object_offset"], est])
                return run
            actions.append(make())
        return actions

    if flags & (EXCEPTION_UNWINDING | EXCEPTION_EXIT_UNWIND):
        for action in local_unwind_actions(state, -1):
            action(rt)
        cpu.set_return(ExceptionContinueSearch)
        return

    if code != CPP_EXCEPTION_CODE and info.header & FH4_EHS:
        # /EHs: only C++ exceptions are caught here
        cpu.set_return(ExceptionContinueSearch)
        return
    params = [struct.unpack("<Q", mem.read(rec_addr + 32 + 8 * i, 8))[0]
              for i in range(4)]
    obj_addr, throw_info_addr = params[1], params[2]
    throw_info = _parse_throw_info(rt, throw_info_addr) \
        if code == CPP_EXCEPTION_CODE and throw_info_addr else None

    for tb in info.try_blocks:
        if not (tb["try_low"] <= state <= tb["try_high"]):
            continue
        for handler in tb["handlers"]:
            adjectives = handler["adjectives"]
            is_ellipsis = bool(adjectives & 0x40) or \
                handler["disp_type"] == 0
            matched = None
            if throw_info is not None:
                if is_ellipsis:
                    matched = throw_info["catchables"][0] \
                        if throw_info["catchables"] else None
                else:
                    catch_name = _type_name(
                        rt, base + handler["disp_type"])
                    for catchable in throw_info["catchables"]:
                        if catchable["type_name"] == catch_name:
                            matched = catchable
                            break
            elif not is_ellipsis:
                continue                  # /EHa: only catch(...)
            if matched is None and not is_ellipsis:
                continue
            signal_frame = rt._dispatch_current[1] \
                if getattr(rt, "_dispatch_current", None) else None
            pending = local_unwind_actions(state, tb["catch_level"])
            catch_slot = establisher + handler["disp_catch_obj"]
            is_reference = bool(adjectives & 0x08)

            def make_catch(matched=matched, handler=handler,
                           catch_slot=catch_slot, obj_addr=obj_addr,
                           is_reference=is_reference,
                           is_ellipsis=is_ellipsis):
                def run(rt_):
                    if matched is not None and not is_ellipsis:
                        adjusted = _adjust_object(rt_, obj_addr, matched)
                        if is_reference:
                            rt_.mem.write(catch_slot,
                                          struct.pack("<Q", adjusted))
                        elif matched["copy_fn"]:
                            rt_.call_guest(matched["copy_fn"],
                                           [catch_slot, adjusted])
                        elif matched["size"] > 0:
                            rt_.mem.write(
                                catch_slot,
                                rt_.mem.read(adjusted, matched["size"]))
                    level = signal_frame.level if signal_frame else 0
                    rt_._cxx_exception_stack.append(
                        (obj_addr, throw_info_addr, level))
                    resume = call_funclet(
                        rt_, base + handler["disp_handler"],
                        [0, establisher], establisher)
                    # continuation: the funclet return value wins when
                    # it is a plausible image address; otherwise the
                    # recorded continuation address (ret_addrs) is used
                    if not (base <= resume < base + 0x10000000) \
                            and handler["ret_addrs"]:
                        resume = base + handler["ret_addrs"][0]
                    rt_._cxx_resume_addr = resume
                return run
            pending.append(make_catch())
            regs = dict(signal_frame.regs) if signal_frame else \
                dict(cpu.reg)
            raise ExecuteHandlerSignal(
                frame_index=signal_frame.index if signal_frame else -1,
                target_rip=0, regs=regs, rsp=establisher, rax=None,
                pending=pending,
                level=stack_level(establisher) or
                (signal_frame.level if signal_frame else -1))
    cpu.set_return(ExceptionContinueSearch)
