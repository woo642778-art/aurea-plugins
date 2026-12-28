"""Minimal AArch64 (ARM64) interpreter subset.

Pure stdlib, sparse paged memory, x0-x30/sp/pc, NZCV, v0-v31 (128-bit).
This exists to *demonstrate* executing hand-written / synthetic ARM64
code (e.g. mapped from a synthetic Mach-O by macho_loader.py) and to
measure how far a real .plugin binary gets before hitting an
unsupported instruction.  It is NOT a complete AArch64 emulator and
must not be described as one.

Implemented (see SUPPORTED):
  integer: mov (orr/movz/movk/movn), add/sub/adds/subs (imm, shifted
    reg, extended reg), and/orr/eor/ands (imm + shifted reg, incl.
    bitmask immediates), bitfield sbfm/ubfm/bfm (sxtb/sxth/sxtw/
    uxtb/uxth/lsl/lsr/asr imm aliases), extr (ror imm), adr/adrp,
    csel/csinc/csinv/csneg, ccmp/ccmn (reg), mul/madd/msub,
    smaddl/smsubl/umaddl/umsubl, udiv/sdiv, lslv/lsrv/asrv/rorv,
    rev/rev16/rbit/clz/cls, cmp/cmn/tst aliases (via adds/subs/ands
    with Rd=31)
  branches: b/bl/br/blr/ret, cbz/cbnz, tbz/tbnz, b.cond
  load/store: ldr/str/ldrb/strb/ldrh/strh/ldrsw/ldrsb/ldrsh (unsigned
    imm, unscaled imm, pre/post-index, register offset with
    extend/shift), ldp/stp (incl. SIMD s/d/q pairs), ldr literal
    (GP + SIMD), SIMD ldr/str b/h/s/d/q in the same addressing modes
  FP scalar (s/d): fmov (reg/imm/GP<->FP), fabs/fneg/fsqrt, fcvt
    s<->d, fadd/fsub/fmul/fdiv/fmax/fmin/fnmul, fcmp (reg/zero),
    fcsel, scvtf/ucvtf, fcvtzs/fcvtzu (+ n/m/p rounding variants,
    saturating, NaN -> 0)
  NEON: movi/mvni/orr-imm/bic-imm (modified immediate), add/sub/mul/
    mla/mls vector, fadd/fsub/fmul/fmla/fmls/fmax/fmin/fdiv/fmulx/
    frecps/frsqrts vector, and/orr/eor/bic/orn/bsl/bit/bif vector,
    dup (element + general), ins (element + general), umov/smov, ext,
    zip/uzp/trn, tbl/tbx, shifts by immediate and register
    (shl/sshr/ushr/ssra/usra/srsra/ursra/srshr/urshr/sli/sri and
    saturating forms), widening/narrowing (sshll/ushll/xtn/shrn/
    sqxtn/uqxtn/sqshrn/uqshrn, saddl/uaddl/ssubl/usubl/saddw/usubw/
    smull/umull/smlal/umlal/addhn/raddhn/subhn/rsubhn), compares
    (cmeq/cmgt/cmge/cmhi/cmhs/cmtst + zero forms, fcmeq/fcmgt/fcmge
    + zero forms), converts (fcvtl/fcvtn/scvtf/ucvtf/fcvtzs/fcvtzu/
    fcvtns/fcvtms/frint*/fabs/fneg/fsqrt/frecpe/frsqrte vector),
    rev16/32/64, cls/clz/cnt, abs/neg/not, sqadd/uqadd/sqsub/uqsub,
    smax/umax/smin/umin, shadd/uhadd/srhadd/urhadd, sqdmulh/
    sqrdmulh, pairwise addp/smaxp/umaxp/sminp/uminp/faddp/fmaxp/
    fminp, reductions addv/smaxv/umaxv/sminv/uminv/fmaxv/fminv/
    fmaxnmv/fminnmv, sdot/udot, by-element mul/mla/mls/fmul/fmla/
    fmls (s/h lanes), ld1/st1 single-structure (lane), ld1r/ld2r/
    ld3r/ld4r, ld1/st1 multi-structure 1-4 registers, and ld2/ld3/
    ld4 + st2/st3/st4 interleave/deinterleave
  system: mrs/msr TPIDR_EL0/TPIDRRO_EL0 (TLS base, settable per
    thread by the runtime), NZCV, FPCR/FPSR (stored; rounding stays
    round-to-nearest-even), CTR_EL0/DCZID_EL0/CNTFRQ_EL0/CNTVCT_EL0/
    ID_AA64PFR0_EL1 reads, hint/barrier space (nop/yield/wfe/wfi/
    sev/dmb/dsb/isb/clrex/bti/csdb -- single-threaded interpreter,
    memory is coherent by construction), dc zva (zeroes the block),
    other cache/TLB maintenance as nop
  PAC (arm64e pointer authentication): pacia/pacib/pacda/pacdb/
    pacga/autia/autib/autda/autdb/xpaci/xpacd, paciasp/autiasp and
    the other hint-space forms, braa/brab/blraa/blrab/braaz/blraaz/
    retaa/retab, ldraa/ldrab.  POLICY: signing and authentication
    are identity operations and pointers stay plain everywhere
    (fixups are resolved to plain pointers by the loader, host
    trampolines are plain, return addresses are plain), so
    authentication never fails and no signature bits ever appear.
    This preserves functional execution of arm64e code; it does NOT
    emulate the security property, and code that depends on a
    signature being present (or on auth failure trapping) will not
    observe it.  pac_ops counts executed PAC instructions.
  atomics: ldxr/stxr/ldaxr/stlxr/ldxp/stxp/ldaxp/stlxp (monitor =
    address+size+expected value, single-threaded), ldar/stlr and
    byte/half forms, LSE ldadd/ldclr/ldeor/ldset/ldsmax/ldsmin/
    ldumax/ldumin/swp/cas (+ a/l/al variants, b/h/w/x sizes)
  scalar extras: fmadd/fmsub/fnmadd/fnmsub, adc/adcs/sbc/sbcs,
    crc32b/h/w/x + crc32cb/h/w/x, fccmp/fccmpe, fixed-point
    scvtf/ucvtf/fcvtz* (imm scale)

Host trampolines: register_host(addr, fn) -- when pc reaches addr the
Python callable runs with the CPU as argument; it returns either None
(continue at x30, i.e. act as a returning function) or an int pc.
AAPCS64 helpers: args()/set_ret() for x0-x7, stack args, s/d args.

NOT implemented (raise UnsupportedInstruction with pc + encoding):
  SVE/SME, NEON crypto (AES/SHA1/SHA256), FP16/BF16 arithmetic,
  exceptions (svc/brk/hlt), half-precision FP, FPCR/FPSR rounding
  modes (round-to-nearest-even only), denormal flushing control,
  precise FP exception flags, and system registers other than the
  ones listed above.
  Memory is unprotected: no page permissions, no alignment faults
  (unaligned accesses succeed), no cache/coherency model.
"""
from __future__ import annotations

import math
import struct

MASK64 = 0xFFFFFFFFFFFFFFFF
MASK32 = 0xFFFFFFFF
MASK128 = (1 << 128) - 1

SUPPORTED = (
    "mov/movz/movk/movn", "add/sub/adds/subs imm+shifted+extended",
    "and/orr/eor/ands imm+shifted", "sbfm/ubfm/bfm/extr",
    "adr/adrp", "b/bl/br/blr/ret", "cbz/cbnz/tbz/tbnz/b.cond",
    "csel/csinc/csinv/csneg/ccmp/ccmn", "madd/msub/mul/long-madd",
    "udiv/sdiv", "lslv/lsrv/asrv/rorv", "rev/rev16/rbit/clz/cls",
    "ldr/str{b,h,sw,sb,sh} imm/unscaled/pre/post/reg-offset",
    "ldp/stp", "ldr literal", "simd ldr/str b/h/s/d/q",
    "fmov/fabs/fneg/fsqrt/fcvt s/d", "fadd/fsub/fmul/fdiv/fmax/fmin",
    "fcmp/fcsel", "scvtf/ucvtf/fcvtz{n,m,p,s} s/d",
    "neon movi/mvni/orr/bic imm", "neon add/sub/mul/mla/mls vector",
    "neon fadd/fsub/fmul/fmla/fmls vector", "neon and/orr/eor/bic/orn",
    "neon dup/ins/umov/smov/ext", "neon zip/uzp/trn", "neon tbl/tbx",
    "neon ld1/st1 single+multi, ld1r/ld2r/ld3r/ld4r",
    "neon ld2/ld3/ld4/st2/st3/st4 interleave",
    "neon shift imm+reg", "neon widen/narrow", "neon compares",
    "neon converts/frint", "neon rev/cls/clz/cnt/abs/neg",
    "neon sqadd/uqadd/smax/umax/shadd", "neon pairwise/reductions",
    "neon sdot/udot", "neon by-element mul/mla/fmla",
    "mrs/msr tpidr_el0/nzcv/fpcr/fpsr/ctr/dczid/cntfrq/cntvct",
    "hint/barrier nop, dc zva",
    "pac identity policy (pac*/aut*/xpac*/braa/blraa/retaa/ldraa)",
    "ldxr/stxr/ldaxr/stlxr/ldxp/stxp/ldar/stlr",
    "lse ldadd/ldclr/ldeor/ldset/ldsmax/ldumax/swp/cas",
    "fmadd/fmsub/fnmadd/fnmsub", "adc/adcs/sbc/sbcs", "crc32*",
)

COND_NAMES = ("eq", "ne", "cs", "cc", "mi", "pl", "vs", "vc",
              "hi", "ls", "ge", "lt", "gt", "le", "al", "nv")


class UnsupportedInstruction(Exception):
    def __init__(self, pc, word, why=""):
        self.pc, self.word = pc, word
        super().__init__(
            f"unsupported instruction 0x{word:08x} at pc=0x{pc:x}"
            + (f" ({why})" if why else ""))


class MemoryFault(Exception):
    pass


def _sext(value, bits):
    return value - (1 << bits) if value >> (bits - 1) & 1 else value


def _ror(value, shift, bits):
    shift %= bits
    mask = (1 << bits) - 1
    value &= mask
    return ((value >> shift) | (value << (bits - shift))) & mask \
        if shift else value


def decode_bitmask_imm(sf, n_bit, immr, imms):
    """DecodeBitMasks for logical immediates; None if reserved."""
    if sf == 0 and n_bit:
        return None
    # len = position of highest set bit in N:~imms (7 bits)
    val = (n_bit << 6) | (~imms & 0x3F)
    length = val.bit_length() - 1
    if length < 1:
        return None
    esize = 1 << length
    levels = esize - 1
    s, r = imms & levels, immr & levels
    if s == levels:
        return None
    welem = (1 << (s + 1)) - 1
    wmask = _ror(welem, r, esize)
    datasize = 64 if sf else 32
    result, pos = 0, 0
    while pos < datasize:
        result |= wmask << pos
        pos += esize
    return result & ((1 << datasize) - 1)


class SparseMemory:
    """Byte-addressed sparse memory, 4 KiB pages, zero-filled reads of
    untouched pages (a mapped image is loaded explicitly)."""

    PAGE = 4096

    def __init__(self):
        self.pages = {}

    def _page(self, addr, create=False):
        key = addr // self.PAGE
        page = self.pages.get(key)
        if page is None and create:
            page = bytearray(self.PAGE)
            self.pages[key] = page
        return page

    def read(self, addr, size):
        out = bytearray()
        while size:
            page = self._page(addr)
            off = addr % self.PAGE
            take = min(size, self.PAGE - off)
            out += page[off:off + take] if page else bytes(take)
            addr += take
            size -= take
        return bytes(out)

    def write(self, addr, data):
        pos = 0
        while pos < len(data):
            page = self._page(addr, create=True)
            off = addr % self.PAGE
            take = min(len(data) - pos, self.PAGE - off)
            page[off:off + take] = data[pos:pos + take]
            addr += take
            pos += take

    def load(self, addr, data):
        self.write(addr, bytes(data))

    def read_int(self, addr, size):
        return int.from_bytes(self.read(addr, size), "little")

    def write_int(self, addr, value, size):
        self.write(addr, (value & ((1 << (size * 8)) - 1))
                   .to_bytes(size, "little"))


class ARM64CPU:
    def __init__(self, memory=None):
        self.mem = memory or SparseMemory()
        self.x = [0] * 31          # x0-x30 (x30 = lr)
        self.sp = 0
        self.pc = 0
        self.n = self.z = self.c = self.v = 0
        self.q = [0] * 32          # v0-v31 as 128-bit ints
        self.hosts = {}            # addr -> callable(cpu) -> int|None
        self.halted = False
        self.steps = 0
        self.trace = None          # optional list to append (pc, word)
        # system-register state (see module docstring for policy)
        self.tpidr_el0 = 0         # TLS base; runtime sets per thread
        self.tpidrro_el0 = 0
        self.fpcr = 0
        self.fpsr = 0
        self.cntfrq_el0 = 24_000_000
        self.cntvct_base = 0
        self.pac_ops = 0           # PAC instructions executed (identity)
        self.exclusive = None      # (addr, size, expected_bytes)

    # -- register helpers -------------------------------------------------
    def get_x(self, reg, sp_ok=False):
        if reg == 31:
            return self.sp if sp_ok else 0
        return self.x[reg]

    def set_x(self, reg, value, sp_ok=False):
        value &= MASK64
        if reg == 31:
            if sp_ok:
                self.sp = value
        else:
            self.x[reg] = value

    def get_w(self, reg, sp_ok=False):
        return self.get_x(reg, sp_ok) & MASK32

    def set_w(self, reg, value, sp_ok=False):
        self.set_x(reg, value & MASK32, sp_ok)

    @property
    def nzcv(self):
        return (self.n << 3) | (self.z << 2) | (self.c << 1) | self.v

    def set_nzcv(self, value):
        self.n = (value >> 3) & 1
        self.z = (value >> 2) & 1
        self.c = (value >> 1) & 1
        self.v = value & 1

    def cond_holds(self, cond):
        n, z, c, v = self.n, self.z, self.c, self.v
        return (z == 1, z == 0, c == 1, c == 0, n == 1, n == 0,
                v == 1, v == 0, c == 1 and z == 0, c == 0 or z == 1,
                n == v, n != v, z == 0 and n == v, z == 1 or n != v,
                True, True)[cond]

    # -- FP helpers ---------------------------------------------------------
    def get_s(self, reg):
        return struct.unpack("<f", struct.pack(
            "<I", self.q[reg] & MASK32))[0]

    def set_s(self, reg, value):
        self.q[reg] = struct.unpack("<I", struct.pack("<f", value))[0]

    def get_d(self, reg):
        return struct.unpack("<d", struct.pack(
            "<Q", self.q[reg] & MASK64))[0]

    def set_d(self, reg, value):
        self.q[reg] = struct.unpack("<Q", struct.pack("<d", value))[0]

    def _fp_get(self, reg, is_double):
        return self.get_d(reg) if is_double else self.get_s(reg)

    def _fp_set(self, reg, value, is_double):
        if is_double:
            self.set_d(reg, value)
        else:
            self.set_s(reg, value)

    # -- host trampolines / AAPCS64 -----------------------------------------
    def register_host(self, addr, fn):
        """When pc == addr, call fn(cpu).  Return None to return to x30
        (normal function return), or an int to jump there."""
        self.hosts[addr & MASK64] = fn
        return addr

    def args(self, count=8):
        """AAPCS64 integer/pointer args: x0-x7 then stack at sp."""
        out = []
        for i in range(count):
            if i < 8:
                out.append(self.x[i])
            else:
                out.append(self.mem.read_int(
                    self.sp + (i - 8) * 8, 8))
        return out

    def set_ret(self, value):
        self.x[0] = value & MASK64

    # native_host.py compatibility (same names as the x86 CPU)
    def arg(self, index):
        return self.args(index + 1)[index]

    def set_return(self, value):
        self.set_ret(value)

    def set_args(self, values):
        for i, value in enumerate(values):
            if i < 8:
                self.x[i] = value & MASK64
            else:
                self.mem.write_int(self.sp + (i - 8) * 8, value, 8)

    def call(self, addr, args=(), max_steps=10_000_000,
             return_addr=0x7EFFFFF00000):
        """Call guest code at addr with AAPCS64 args; run until it
        returns to return_addr (a host trampoline that halts)."""
        self.set_args(list(args))
        self.x[30] = return_addr
        self.pc = addr
        self.halted = False
        sentinel = object()

        def _done(cpu):
            cpu.halted = True
            return cpu.pc
        previous = self.hosts.get(return_addr, sentinel)
        self.hosts[return_addr] = _done
        try:
            self.run(max_steps)
        finally:
            if previous is sentinel:
                self.hosts.pop(return_addr, None)
            else:
                self.hosts[return_addr] = previous
        return self.x[0]

    # -- main loop ------------------------------------------------------------
    def run(self, max_steps=10_000_000):
        while not self.halted:
            if self.steps >= max_steps:
                raise RuntimeError(
                    f"step limit {max_steps} reached at pc=0x{self.pc:x}")
            self.step()
        return self.steps

    def step(self):
        pc = self.pc
        host = self.hosts.get(pc)
        if host is not None:
            self.steps += 1
            result = host(self)
            if not self.halted:
                self.pc = (self.x[30] if result is None else result) \
                    & MASK64
            return
        word = self.mem.read_int(pc, 4)
        if self.trace is not None:
            self.trace.append((pc, word))
        self.steps += 1
        self.pc = (pc + 4) & MASK64   # default next; branches override
        self._execute(pc, word)

    # -- flag computation ------------------------------------------------------
    def _add_with_carry(self, a, b, carry, bits):
        mask = (1 << bits) - 1
        a &= mask
        b &= mask
        total = a + b + carry
        result = total & mask
        sign = 1 << (bits - 1)
        self.n = 1 if result & sign else 0
        self.z = 1 if result == 0 else 0
        self.c = 1 if total >> bits else 0
        self.v = 1 if ((a ^ result) & (b ^ result) & sign) else 0
        return result

    def _set_flags_logical(self, result, bits):
        mask = (1 << bits) - 1
        result &= mask
        self.n = 1 if result >> (bits - 1) & 1 else 0
        self.z = 1 if result == 0 else 0
        self.c = 0
        self.v = 0
        return result

    # ======================================================================
    def _execute(self, pc, w):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        sf = (w >> 31) & 1
        bits = 64 if sf else 32
        mask = MASK64 if sf else MASK32

        def unsupported(why=""):
            raise UnsupportedInstruction(pc, w, why)

        # ---- branches / exceptions -------------------------------------
        if (w & 0x7C000000) == 0x14000000:            # b / bl
            if w >> 31:
                self.x[30] = (pc + 4) & MASK64
            self.pc = (pc + (_sext(w & 0x3FFFFFF, 26) << 2)) & MASK64
            return
        if (w & 0xFF000010) == 0x54000000:            # b.cond
            if self.cond_holds(w & 0xF):
                self.pc = (pc + (_sext((w >> 5) & 0x7FFFF, 19) << 2)) \
                    & MASK64
            return
        if (w & 0x7E000000) == 0x34000000:            # cbz / cbnz
            val = self.get_x(rd) & mask
            if (val == 0) == (((w >> 24) & 1) == 0):
                self.pc = (pc + (_sext((w >> 5) & 0x7FFFF, 19) << 2)) \
                    & MASK64
            return
        if (w & 0x7E000000) == 0x36000000:            # tbz / tbnz
            bit = (((w >> 31) & 1) << 5) | ((w >> 19) & 31)
            val = (self.get_x(rd) >> bit) & 1
            if (val == 1) == (((w >> 24) & 1) == 1):
                self.pc = (pc + (_sext((w >> 5) & 0x3FFF, 14) << 2)) \
                    & MASK64
            return
        if (w & 0xFFFFFC1F) in (0xD61F0000, 0xD63F0000, 0xD65F0000):
            target = self.get_x(rn)
            if (w & 0xFFFFFC1F) == 0xD63F0000:        # blr
                self.x[30] = (pc + 4) & MASK64
            self.pc = target & MASK64                 # br / ret
            return
        # PAC branches: braa/brab/blraa/blrab (modifier in Rm) and
        # braaz/brabz/blraaz/blrabz (modifier zero); retaa/retab.
        # Identity policy: branch to the plain target (see docstring).
        if (w & 0xFFFFF800) in (0xD71F0800, 0xD73F0800) or \
                (w & 0xFFFFFC00) in (0xD61F0800, 0xD63F0800) or \
                w in (0xD65F0BFF, 0xD65F0FFF):       # retaa/retab
            self.pac_ops += 1
            if (w & 0xFFFFF800) == 0xD73F0800 or \
                    (w & 0xFFFFFC00) == 0xD63F0800:  # blraa/blraaz
                self.x[30] = (pc + 4) & MASK64
            target = self.x[30] if w in (0xD65F0BFF, 0xD65F0FFF) \
                else self.get_x(rn)
            self.pc = target & MASK64
            return
        if (w & 0xFF000000) == 0xD4000000:
            unsupported("exception generation (svc/brk/hlt)")
        if (w >> 22) == 0b1101010100:                 # system space
            if self._system(pc, w):
                return
            unsupported("system instruction")
        # PAC data-processing: pacia/pacib/pacda/pacdb/autia/autib/
        # autda/autdb (0xDAC1xxxx), xpaci/xpacd, pacga (0x9AC2xxxx).
        # Identity policy: result register keeps the plain pointer.
        if (w & 0xFFFF0000) == 0xDAC10000 and \
                (((w >> 10) & 0x3F) <= 7 or
                 ((w >> 10) & 0x3F) in (16, 17) and rn == 31):
            # Xd is both source and destination; identity = no-op.
            self.pac_ops += 1
            return
        # ldraa/ldrab: load + authenticate (identity) with imm10<<3,
        # writeback variant when bit11 set.
        if (w & 0xFF200400) == 0xF8200400:
            imm = _sext((w >> 12) & 0x1FF, 9) << 3
            base = self.get_x(rn, sp_ok=True)
            addr = (base + imm) & MASK64
            self.pac_ops += 1
            self.set_x(rd, self.mem.read_int(addr, 8))
            if (w >> 11) & 1:
                self.set_x(rn, addr, sp_ok=True)
            return
        # adc/adcs/sbc/sbcs: sf op S 11010000 Rm 000000 Rn Rd
        if ((w >> 21) & 0xFF) == 0b11010000 and ((w >> 10) & 0x3F) == 0:
            a, b = self.get_x(rn) & mask, self.get_x(rm) & mask
            saved = (self.n, self.z, self.c, self.v)
            if (w >> 30) & 1:                         # sbc: a + ~b + c
                result = self._add_with_carry(a, ~b & mask, self.c, bits)
            else:                                     # adc: a + b + c
                result = self._add_with_carry(a, b, self.c, bits)
            if not ((w >> 29) & 1):                   # adc/sbc: no flags
                self.n, self.z, self.c, self.v = saved
            self.set_x(rd, result)
            return
        # fmadd/fmsub/fnmadd/fnmsub: 0 0 0 11111 ftype o1 Rm o0 Ra Rn Rd
        if (w & 0xFF000000) == 0x1F000000:
            ftype = (w >> 22) & 3
            if ftype not in (0, 1):
                unsupported("fmadd FP16")
            is_double = ftype == 1
            ra = (w >> 10) & 31
            prod = self._fp_get(rn, is_double) * \
                self._fp_get(rm, is_double)
            if (w >> 21) & 1:                         # fnmadd/fnmsub
                prod = -prod
            acc = self._fp_get(ra, is_double)
            result = acc - prod if (w >> 15) & 1 else acc + prod
            self._fp_set(rd, result, is_double)
            return
        # atomics / exclusives (before generic load/store)
        if self._atomics(pc, w):
            return

        # ---- adr / adrp --------------------------------------------------
        if (w & 0x1F000000) == 0x10000000:
            imm = _sext(((w >> 5) & 0x7FFFF) << 2 | ((w >> 29) & 3), 21)
            if w >> 31:                               # adrp
                self.set_x(rd, (pc & ~0xFFF) + (imm << 12))
            else:
                self.set_x(rd, pc + imm)
            return

        # ---- data processing, immediate ----------------------------------
        group = (w >> 23) & 0x3F
        if group == 0b100010:                         # add/sub imm
            op, setflags = (w >> 30) & 1, (w >> 29) & 1
            imm = (w >> 10) & 0xFFF
            if (w >> 22) & 1:
                imm <<= 12
            a = self.get_x(rn, sp_ok=True) & mask
            if op:
                result = self._add_with_carry(a, ~imm & mask, 1, bits) \
                    if setflags else (a - imm) & mask
            else:
                result = self._add_with_carry(a, imm, 0, bits) \
                    if setflags else (a + imm) & mask
            self.set_x(rd, result, sp_ok=not setflags)
            return
        if group == 0b100100:                         # logical imm
            opc = (w >> 29) & 3
            imm = decode_bitmask_imm(sf, (w >> 22) & 1,
                                     (w >> 16) & 63, (w >> 10) & 63)
            if imm is None:
                unsupported("reserved bitmask immediate")
            a = self.get_x(rn) & mask  # Rn=31 is XZR for logical imm
            result = (a & imm, a | imm, a ^ imm, a & imm)[opc]
            if opc == 3:
                result = self._set_flags_logical(result, bits)
            self.set_x(rd, result, sp_ok=(opc == 1))
            return
        if group == 0b100101:                         # movz/movn/movk
            opc, hw = (w >> 29) & 3, (w >> 21) & 3
            imm = ((w >> 5) & 0xFFFF) << (hw * 16)
            if not sf and hw > 1:
                unsupported("mov wide hw>1 in 32-bit")
            if opc == 0:                              # movn
                result = ~imm & mask
            elif opc == 2:                            # movz
                result = imm & mask
            elif opc == 3:                            # movk
                cur = self.get_x(rd) & mask
                result = (cur & ~(0xFFFF << (hw * 16))) | imm
                result &= mask
            else:
                unsupported("mov wide opc=01")
            self.set_x(rd, result)
            return
        if group == 0b100110:                         # bitfield
            opc = (w >> 29) & 3
            n_bit, immr, imms = (w >> 22) & 1, (w >> 16) & 63, \
                (w >> 10) & 63
            if bool(n_bit) != bool(sf):
                unsupported("bitfield N/sf mismatch")
            if imms >= immr:
                width, dst_pos = imms - immr + 1, 0
                field = (self.get_x(rn) & mask) >> immr
            else:
                width, dst_pos = imms + 1, bits - immr
                field = self.get_x(rn) & mask
            if width > bits:
                unsupported("bitfield width")
            field &= (1 << width) - 1
            if opc == 0:                              # sbfm
                signed = _sext(field, width)
                result = (signed << dst_pos) & mask
            elif opc == 2:                            # ubfm
                result = (field << dst_pos) & mask
            elif opc == 1:                            # bfm
                cur = self.get_x(rd) & mask
                fmask = ((1 << width) - 1) << dst_pos
                result = (cur & ~fmask) | (field << dst_pos)
                result &= mask
            else:
                unsupported("bitfield opc=11")
            self.set_x(rd, result)
            return
        if group == 0b100111 and ((w >> 29) & 3) == 0:  # extr
            imms = (w >> 10) & 63
            if imms >= bits:
                unsupported("extr imms")
            concat = (self.get_x(rm) & mask) << bits | \
                (self.get_x(rn) & mask)
            self.set_x(rd, (concat >> imms) & mask)
            return

        # ---- data processing, register -----------------------------------
        if ((w >> 24) & 0x1F) == 0b01011:             # add/sub reg
            op, setflags = (w >> 30) & 1, (w >> 29) & 1
            a = self.get_x(rn, sp_ok=True) & mask
            if (w >> 21) & 1:                         # extended reg
                if ((w >> 22) & 3) != 0:
                    unsupported("add/sub extended shift field")
                option, imm3 = (w >> 13) & 7, (w >> 10) & 7
                if imm3 > 4:
                    unsupported("extend shift > 4")
                b = self._extend(self.get_x(rm), option) << imm3
            else:                                     # shifted reg
                shift_type, imm6 = (w >> 22) & 3, (w >> 10) & 63
                if not sf and imm6 >= 32:
                    unsupported("shift >= 32 in 32-bit")
                b = self._shift(self.get_x(rm) & mask, shift_type,
                                imm6, bits)
            b &= mask
            if op:
                result = self._add_with_carry(a, ~b & mask, 1, bits) \
                    if setflags else (a - b) & mask
            else:
                result = self._add_with_carry(a, b, 0, bits) \
                    if setflags else (a + b) & mask
            self.set_x(rd, result, sp_ok=not setflags)
            return
        if ((w >> 24) & 0x1F) == 0b01010:             # logical shifted reg
            opc, shift_type = (w >> 29) & 3, (w >> 22) & 3
            imm6 = (w >> 10) & 63
            if not sf and imm6 >= 32:
                unsupported("shift >= 32 in 32-bit")
            b = self._shift(self.get_x(rm) & mask, shift_type, imm6, bits)
            if (w >> 21) & 1:                         # N: invert
                b = ~b & mask
            a = self.get_x(rn) & mask
            result = (a & b, a | b, a ^ b, a & b)[opc]
            if opc == 3:
                result = self._set_flags_logical(result, bits)
            self.set_x(rd, result)
            return
        if ((w >> 21) & 0xFF) == 0xD6:                # 1/2-source DP
            opcode = (w >> 10) & 63
            a = self.get_x(rn) & mask
            if (w >> 30) & 1:                         # 1-source
                if (w >> 29) & 1 or ((w >> 16) & 31) != 0:
                    unsupported("1-source DP variant")
                if opcode == 0:                       # rbit
                    result = int(format(a, f"0{bits}b")[::-1], 2)
                elif opcode == 1:                     # rev16
                    result = 0
                    for i in range(0, bits, 16):
                        chunk = (a >> i) & 0xFFFF
                        result |= (((chunk & 0xFF) << 8)
                                   | (chunk >> 8)) << i
                elif opcode in (2, 3):                # rev / rev32
                    if sf and opcode == 2:            # rev32 x
                        result = 0
                        for i in range(0, 64, 32):
                            chunk = (a >> i) & MASK32
                            result |= int.from_bytes(
                                chunk.to_bytes(4, "little"), "big") << i
                    else:
                        result = int.from_bytes(
                            a.to_bytes(bits // 8, "little"), "big")
                elif opcode == 4:                     # clz
                    result = bits - a.bit_length() if a else bits
                elif opcode == 5:                     # cls
                    sign = (a >> (bits - 1)) & 1
                    count = 0
                    for i in range(bits - 2, -1, -1):
                        if ((a >> i) & 1) == sign:
                            count += 1
                        else:
                            break
                    result = count
                else:
                    unsupported(f"1-source DP opcode {opcode}")
                self.set_x(rd, result & mask)
                return
            b = self.get_x(rm) & mask                 # 2-source
            shift = b % bits
            if opcode == 2:                           # udiv
                result = a // b if b else 0
            elif opcode == 3:                         # sdiv
                sa, sb = _sext(a, bits), _sext(b, bits)
                if sb == 0:
                    result = 0
                elif sa == -(1 << (bits - 1)) and sb == -1:
                    result = sa
                else:
                    result = abs(sa) // abs(sb)
                    if (sa < 0) != (sb < 0):
                        result = -result
            elif opcode == 8:                         # lslv
                result = a << shift
            elif opcode == 9:                         # lsrv
                result = a >> shift
            elif opcode == 10:                        # asrv
                result = _sext(a, bits) >> shift
            elif opcode == 11:                        # rorv
                result = _ror(a, shift, bits)
            elif opcode == 12 and sf:                 # pacga (identity)
                self.pac_ops += 1
                result = a
            elif 16 <= opcode <= 23:                  # crc32{b,h,w,x,c*}
                # operand width from opcode low bits; sf=1 only for x
                width = (8, 16, 32, 64)[opcode & 3]
                if width == 64 and not sf:
                    unsupported("crc32x needs sf=1")
                # crc32: IEEE reflected; crc32c: Castagnoli reflected
                poly = 0x82F63B78 if opcode >= 20 else 0xEDB88320
                crc = a & MASK32
                data = self.get_x(rm) & ((1 << width) - 1)
                for i in range(width):
                    bit = ((crc ^ data) & 1)
                    crc >>= 1
                    data >>= 1
                    if bit:
                        crc ^= poly
                result = crc & MASK32
            else:
                unsupported(f"2-source DP opcode {opcode}")
            self.set_x(rd, result & mask)
            return
        if ((w >> 24) & 0x1F) == 0b11011:             # 3-source DP
            op54, o0 = (w >> 21) & 7, (w >> 15) & 1
            ra = (w >> 10) & 31
            a, b, acc = self.get_x(rn), self.get_x(rm), self.get_x(ra)
            if op54 == 0:                             # madd/msub
                prod = (a & mask) * (b & mask)
                result = (acc & mask) - prod if o0 else (acc & mask) + prod
                self.set_x(rd, result & mask)
                return
            if not sf:
                unsupported("long multiply needs sf=1")
            if op54 == 1:                             # smaddl/smsubl
                prod = _sext(a & MASK32, 32) * _sext(b & MASK32, 32)
            elif op54 == 5:                           # umaddl/umsubl
                prod = (a & MASK32) * (b & MASK32)
            elif op54 in (2, 6):                      # smulh/umulh
                if ra != 31 or o0:
                    unsupported("mulh variant")
                if op54 == 2:
                    prod = _sext(a, 64) * _sext(b, 64)
                    self.set_x(rd, (prod >> 64) & MASK64)
                else:
                    self.set_x(rd, ((a * b) >> 64) & MASK64)
                return
            else:
                unsupported(f"3-source DP op54={op54}")
            result = acc - prod if o0 else acc + prod
            self.set_x(rd, result & MASK64)
            return
        if ((w >> 21) & 0xFF) == 0xD4:                # cond select
            op, op2, cond = (w >> 30) & 1, (w >> 10) & 3, (w >> 12) & 15
            a, b = self.get_x(rn) & mask, self.get_x(rm) & mask
            if op2 == 0:
                alt = ~b & mask if op else b          # csinv / csel
            elif op2 == 1:
                alt = (-b) & mask if op else (b + 1) & mask  # csneg/csinc
            else:
                unsupported("cond select op2")
            self.set_x(rd, a if self.cond_holds(cond) else alt)
            return
        if ((w >> 21) & 0xFF) == 0xD2 and ((w >> 29) & 1) and \
                ((w >> 10) & 3) in (0, 2):
            # ccmp/ccmn: bits11-10 = 00 register, 10 immediate (imm5)
            op, cond = (w >> 30) & 1, (w >> 12) & 15
            if self.cond_holds(cond):
                a = self.get_x(rn) & mask
                if (w >> 11) & 1:
                    b = rm                            # imm5
                else:
                    b = self.get_x(rm) & mask
                if op:                                # ccmp: a - b
                    self._add_with_carry(a, ~b & mask, 1, bits)
                else:                                 # ccmn: a + b
                    self._add_with_carry(a, b, 0, bits)
            else:
                self.set_nzcv(w & 0xF)
            return

        # ---- load/store ----------------------------------------------------
        if self._load_store(pc, w):
            return

        # ---- FP scalar / NEON ---------------------------------------------
        if self._fp_neon(pc, w):
            return

        unsupported()

    # ======================================================================
    # System instructions: hint/barrier space, mrs/msr, sys (cache ops).
    # Single-threaded coherent interpreter: barriers and cache/TLB
    # maintenance are no-ops except dc zva, which zeroes its block.
    _SYSREG_NAMES = {
        0x5E82: "TPIDR_EL0", 0x5E83: "TPIDRRO_EL0",
        0x5A10: "NZCV", 0x5A20: "FPCR", 0x5A21: "FPSR",
        0x5801: "CTR_EL0", 0x5807: "DCZID_EL0",
        0x5F00: "CNTFRQ_EL0", 0x5F02: "CNTVCT_EL0",
        0x7000: "MIDR_EL1", 0x7005: "MPIDR_EL1",
        0x7020: "ID_AA64PFR0_EL1", 0x7021: "ID_AA64PFR1_EL1",
        0x7028: "ID_AA64DFR0_EL1", 0x7030: "ID_AA64ISAR0_EL1",
        0x7031: "ID_AA64ISAR1_EL1", 0x7038: "ID_AA64MMFR0_EL1",
    }

    def _system(self, pc, w):
        rd = w & 31
        # hint space: 1101010100 00 011 0010 imm7 11111 (nop, yield,
        # wfe/wfi/sev/sevl, paciasp/autiasp/... , bti, csdb, xpaclri)
        if (w & 0xFFFFF01F) == 0xD503201F:
            imm7 = (w >> 5) & 0x7F
            if imm7 in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E,
                        0x0F, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D,
                        0x1E, 0x1F):
                self.pac_ops += 1          # PAC hint forms (identity)
            return True
        # barriers / clrex / msr-immediate (daifset etc.): nop here
        if (w & 0xFFFFF000) in (0xD5033000, 0xD5034000):
            return True
        if (w >> 20) & 1:
            # mrs (L=1) / msr register (L=0), sysreg id = bits19..5
            sysreg = (w >> 5) & 0x7FFF
            name = self._SYSREG_NAMES.get(sysreg)
            if name is None:
                raise UnsupportedInstruction(
                    pc, w, f"system register id 0x{sysreg:04x}")
            if (w >> 21) & 1:                          # mrs
                if name == "TPIDR_EL0":
                    value = self.tpidr_el0
                elif name == "TPIDRRO_EL0":
                    value = self.tpidrro_el0
                elif name == "NZCV":
                    value = self.nzcv << 28
                elif name == "FPCR":
                    value = self.fpcr
                elif name == "FPSR":
                    value = self.fpsr
                elif name == "CTR_EL0":
                    # DminLine=IminLine=4 (64B lines), IDC/DIC set
                    value = 0xB4440004
                elif name == "DCZID_EL0":
                    value = 4               # BS=4 -> 64-byte ZVA block
                elif name == "CNTFRQ_EL0":
                    value = self.cntfrq_el0
                elif name == "CNTVCT_EL0":
                    value = self.cntvct_base + self.steps
                elif name == "ID_AA64PFR0_EL1":
                    # EL0/EL1 AArch64, FP+AdvSIMD present, no SVE
                    value = 0x0000001100000011
                elif name == "ID_AA64ISAR0_EL1":
                    # AES/SHA1/SHA256/CRC32/atomics/dotprod fields set
                    value = 0x0001211101112120
                elif name == "ID_AA64ISAR1_EL1":
                    value = 0x0000000000000001   # DPB-ish; minimal
                else:
                    value = 0
                self.set_x(rd, value)
            else:                                      # msr
                value = self.get_x(rd)
                if name == "TPIDR_EL0":
                    self.tpidr_el0 = value & MASK64
                elif name == "TPIDRRO_EL0":
                    self.tpidrro_el0 = value & MASK64
                elif name == "NZCV":
                    self.set_nzcv((value >> 28) & 0xF)
                elif name == "FPCR":
                    self.fpcr = value & MASK32
                elif name == "FPSR":
                    self.fpsr = value & MASK32
                # CTR/DCZID/CNTFRQ/ID regs are read-only: ignore writes
            return True
        # sys / sysl: cache, TLB, address-translation maintenance.
        # dc zva (S3_3_C7_C4_1) zeroes a 64-byte block at Xt.
        if (w & ~31) == 0xD50B7420:
            addr = self.get_x(rd) & ~63
            self.mem.write(addr, bytes(64))
            return True
        crn = (w >> 12) & 0xF
        if crn in (7, 8):       # dc/ic/at/tlbi families: nop (coherent)
            return True
        return False

    # ======================================================================
    def _atomics(self, pc, w):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        size = (w >> 30) & 3
        nbytes = 1 << size
        base = self.get_x(rn, sp_ok=True) & MASK64

        # LSE atomics: size 111000 R A Rs o3 opc Rn Rt
        if ((w >> 24) & 0x3F) == 0b111000 and ((w >> 21) & 1) == 1 \
                and ((w >> 10) & 3) == 0:
            opc = (w >> 12) & 7
            o3 = (w >> 15) & 1
            old = self.mem.read_int(base, nbytes)
            operand = self.get_x(rm) & ((1 << (nbytes * 8)) - 1)
            sign = lambda v: _sext(v, nbytes * 8)  # noqa: E731
            if o3 and opc == 0:
                new = operand                              # swp
            elif o3:
                return False
            elif opc == 0:
                new = old + operand                        # ldadd
            elif opc == 1:
                new = old & ~operand                       # ldclr
            elif opc == 2:
                new = old ^ operand                        # ldeor
            elif opc == 3:
                new = old | operand                        # ldset
            elif opc == 4:
                new = old if sign(old) >= sign(operand) else operand
            elif opc == 5:
                new = old if sign(old) <= sign(operand) else operand
            elif opc == 6:
                new = max(old, operand)                    # ldumax
            else:
                new = min(old, operand)                    # ldumin
            self.mem.write_int(base, new, nbytes)
            if rd != 31:
                if size == 3:
                    self.set_x(rd, old)
                else:
                    self.set_w(rd, old)
            self.exclusive = None
            return True

        # exclusive / ordered / cas class: size 001000 o2 L o1 Rs o0
        # Rt2 Rn Rt
        if ((w >> 24) & 0x3F) != 0b001000:
            return False
        o2, load, o1 = (w >> 23) & 1, (w >> 22) & 1, (w >> 21) & 1
        rs, o0, rt2 = rm, (w >> 15) & 1, (w >> 10) & 31
        if not o2 and o1 and rt2 == 31 and size in (0, 1):
            # casp/caspa/caspl/caspal: register pairs, element size
            # 4 (size=0) or 8 (size=1); Rs/Rt are even pair bases.
            elem = 4 if size == 0 else 8
            old = self.mem.read(base, elem * 2)
            expected = b"".join(
                (self.get_x(rs + i) & ((1 << (elem * 8)) - 1))
                .to_bytes(elem, "little") for i in (0, 1))
            if old == expected:
                self.mem.write(base, b"".join(
                    (self.get_x(rd + i) & ((1 << (elem * 8)) - 1))
                    .to_bytes(elem, "little") for i in (0, 1)))
            for i in (0, 1):
                val = int.from_bytes(old[i * elem:(i + 1) * elem],
                                     "little")
                if elem == 8:
                    self.set_x(rs + i, val)
                else:
                    self.set_w(rs + i, val)
            self.exclusive = None
            return True
        if o2 and o1 and rt2 == 31:
            # cas/casa/casl/casal (+ b/h): Rs=expected, Rt=desired,
            # result (old) written back to Rs.
            old = self.mem.read_int(base, nbytes)
            expected = self.get_x(rs) & ((1 << (nbytes * 8)) - 1)
            if old == expected:
                self.mem.write_int(base, self.get_x(rd), nbytes)
            if size == 3:
                self.set_x(rs, old)
            else:
                self.set_w(rs, old)
            self.exclusive = None
            return True
        if o2 and o1 == 0 and rs == 31 and rt2 == 31:
            # ldar (L=1,o0=1) / stlr (L=0,o0=1) and byte/half forms
            if not o0:
                return False
            if load:
                val = self.mem.read_int(base, nbytes)
                if size == 3:
                    self.set_x(rd, val)
                else:
                    self.set_w(rd, val)
            else:
                self.mem.write_int(base, self.get_x(rd), nbytes)
                self.exclusive = None
            return True
        if o2 or o1:
            return False
        # ldxr/ldaxr/stxr/stlxr (rt2=31) and pair forms (rt2 != 31,
        # size 2=w pair / 3=x pair)
        pair = rt2 != 31
        total = nbytes * (2 if pair else 1)
        if load:
            raw = self.mem.read(base, total)
            self.exclusive = (base, total, raw)
            if pair:
                for i, rt in enumerate((rd, rt2)):
                    val = int.from_bytes(
                        raw[i * nbytes:(i + 1) * nbytes], "little")
                    if size == 3:
                        self.set_x(rt, val)
                    else:
                        self.set_w(rt, val)
            else:
                val = int.from_bytes(raw, "little")
                if size == 3:
                    self.set_x(rd, val)
                else:
                    self.set_w(rd, val)
            return True
        # store-exclusive: succeed iff monitor matches and the value
        # is unchanged since the load-exclusive (single-thread model;
        # ABA through an identical rewrite is not distinguished).
        ok = (self.exclusive is not None
              and self.exclusive[0] == base
              and self.exclusive[1] == total
              and self.mem.read(base, total) == self.exclusive[2])
        if ok:
            if pair:
                raw = b"".join(
                    (self.get_x(rt) & ((1 << (nbytes * 8)) - 1))
                    .to_bytes(nbytes, "little") for rt in (rd, rt2))
            else:
                raw = (self.get_x(rd) & ((1 << (nbytes * 8)) - 1)) \
                    .to_bytes(nbytes, "little")
            self.mem.write(base, raw)
        self.set_w(rs, 0 if ok else 1)
        self.exclusive = None
        return True

    def _shift(self, value, shift_type, amount, bits):
        mask = (1 << bits) - 1
        value &= mask
        if shift_type == 0:
            return (value << amount) & mask
        if shift_type == 1:
            return value >> amount
        if shift_type == 2:
            return (_sext(value, bits) >> amount) & mask
        return _ror(value, amount, bits)

    @staticmethod
    def _extend(value, option):
        widths = (8, 16, 32, 64, 8, 16, 32, 64)
        width = widths[option]
        raw = value & ((1 << width) - 1) if width < 64 else value
        if option >= 4:                               # sign-extend
            return _sext(raw, width) & MASK64
        return raw

    # ======================================================================
    def _load_store(self, pc, w):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        size = (w >> 30) & 3
        v_bit = (w >> 26) & 1
        opc = (w >> 22) & 3

        # ldr literal (GP + SIMD)
        if ((w >> 24) & 0x3F) in (0b011000, 0b011100):
            addr = (pc + (_sext((w >> 5) & 0x7FFFF, 19) << 2)) & MASK64
            if v_bit:
                nbytes = (4, 8, 16, 16)[size] if size < 3 else 16
                # opc=size for SIMD literal: 00 s, 01 d, 10 q
                nbytes = (4, 8, 16)[size] if size <= 2 else None
                if nbytes is None:
                    raise UnsupportedInstruction(pc, w, "SIMD literal size")
                self.q[rd] = self.mem.read_int(addr, nbytes)
            else:
                if size == 0:
                    self.set_w(rd, self.mem.read_int(addr, 4))
                elif size == 1:
                    self.set_x(rd, self.mem.read_int(addr, 8))
                elif size == 2:
                    self.set_x(rd, _sext(self.mem.read_int(addr, 4), 32)
                               & MASK64)
                else:
                    return True                       # prfm literal: nop
            return True

        # load/store pair
        if ((w >> 25) & 0x1F) in (0b10100, 0b10110):
            mode, load = (w >> 23) & 3, (w >> 22) & 1
            rt2 = (w >> 10) & 31
            if v_bit:
                nbytes = (4, 8, 16)[size] if size <= 2 else None
                if nbytes is None:
                    raise UnsupportedInstruction(pc, w, "SIMD pair size")
            else:
                if size == 1 and not load:
                    raise UnsupportedInstruction(pc, w, "stp signed-word")
                if size == 3:
                    raise UnsupportedInstruction(pc, w, "GP pair opc=11")
                nbytes = 8 if size == 2 else 4
            offset = _sext((w >> 15) & 0x7F, 7) * nbytes
            base = self.get_x(rn, sp_ok=True)
            addr = base + offset if mode != 1 else base
            if mode not in (1, 2, 3):
                raise UnsupportedInstruction(pc, w, "pair mode")
            if load:
                for i, rt in enumerate((rd, rt2)):
                    val = self.mem.read_int(addr + i * nbytes, nbytes)
                    if v_bit:
                        self.q[rt] = val
                    elif size == 1:                   # ldpsw
                        self.set_x(rt, _sext(val, 32) & MASK64)
                    elif size == 2:
                        self.set_x(rt, val)
                    else:
                        self.set_w(rt, val)
            else:
                for i, rt in enumerate((rd, rt2)):
                    val = self.q[rt] if v_bit else self.get_x(rt)
                    self.mem.write_int(addr + i * nbytes, val, nbytes)
            if mode in (1, 3):                        # post/pre writeback
                self.set_x(rn, base + offset, sp_ok=True)
            return True

        # single register: bits29-27=111, bit26=V
        if ((w >> 27) & 7) != 0b111:
            return False
        cls = (w >> 24) & 3
        base = self.get_x(rn, sp_ok=True)
        writeback = None
        if cls == 1:                                  # unsigned imm
            if v_bit:
                nbytes = self._simd_ls_size(pc, w, size, opc)
                offset = ((w >> 10) & 0xFFF) * nbytes
            else:
                offset = ((w >> 10) & 0xFFF) << size
            addr = base + offset
        elif cls == 0:
            if (w >> 21) & 1:                         # register offset
                if ((w >> 10) & 3) != 2:
                    return False
                option, s_bit = (w >> 13) & 7, (w >> 12) & 1
                if v_bit:
                    nbytes = self._simd_ls_size(pc, w, size, opc)
                    shift = (nbytes.bit_length() - 1) if s_bit else 0
                else:
                    shift = size if s_bit else 0
                ext = self._extend(self.get_x(rm), option)
                addr = base + ((ext << shift) & MASK64)
            else:
                mode = (w >> 10) & 3
                imm9 = _sext((w >> 12) & 0x1FF, 9)
                if mode == 0:                         # unscaled
                    addr = base + imm9
                elif mode == 3:                       # pre-index
                    addr = base + imm9
                    writeback = addr
                elif mode == 1:                       # post-index
                    addr = base
                    writeback = base + imm9
                else:
                    return False
        else:
            return False

        addr &= MASK64
        if v_bit:
            nbytes = self._simd_ls_size(pc, w, size, opc)
            if opc in (0, 2):                         # store (incl. q)
                self.mem.write_int(addr, self.q[rd], nbytes)
            else:                                     # load
                self.q[rd] = self.mem.read_int(addr, nbytes)
        else:
            nbytes = 1 << size
            if opc == 0:                              # store
                self.mem.write_int(addr, self.get_x(rd), nbytes)
            elif opc == 1:                            # load zero-extend
                val = self.mem.read_int(addr, nbytes)
                if size == 3:
                    self.set_x(rd, val)
                else:
                    self.set_w(rd, val)
            elif opc == 2:                            # load sign-extend 64
                if size == 3:
                    return True                       # prfm: nop
                val = _sext(self.mem.read_int(addr, nbytes), nbytes * 8)
                self.set_x(rd, val & MASK64)
            else:                                     # sign-extend to 32
                if size == 3:
                    raise UnsupportedInstruction(pc, w, "ldrs opc=11 size=3")
                val = _sext(self.mem.read_int(addr, nbytes), nbytes * 8)
                self.set_w(rd, val & MASK32)
        if writeback is not None:
            self.set_x(rn, writeback & MASK64, sp_ok=True)
        return True

    @staticmethod
    def _simd_ls_size(pc, w, size, opc):
        """SIMD load/store single-reg: opc 00/01 = b/h/s/d by size,
        opc 10/11 with size 00 = q (128-bit)."""
        if opc in (2, 3):
            if size != 0:
                raise UnsupportedInstruction(pc, w, "SIMD ls opc/size")
            return 16
        return 1 << size

    # ======================================================================
    def _fp_neon(self, pc, w):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        top = (w >> 24) & 0xFF

        # ---- scalar FP: 00011110 / 10011110 (sf) -------------------------
        if top in (0x1E, 0x9E):
            ftype = (w >> 22) & 3
            if ftype not in (0, 1):
                raise UnsupportedInstruction(pc, w, "FP16 scalar")
            is_double = ftype == 1
            # conversions / fmov GP<->FP: bits15-10 == 000000, or a
            # fixed-point scale in bits15-10 for scvtf/fcvtz* forms
            if self._is_fp_convert(w) or self._is_fp_fixed_convert(w):
                return self._fp_convert(pc, w, rd, rn, is_double)
            if ((w >> 21) & 1) == 0:
                raise UnsupportedInstruction(pc, w, "FP class bit21=0")
            if ((w >> 10) & 0xF) == 0b0101:
                # fccmp/fccmpe: cond bits15-12, nzcv bits3-0, bit4=E
                cond = (w >> 12) & 15
                if self.cond_holds(cond):
                    self._fp_compare(self._fp_get(rn, is_double),
                                     self._fp_get(rm, is_double))
                else:
                    self.set_nzcv(w & 0xF)
                return True
            if ((w >> 10) & 3) == 2 and ((w >> 12) & 0xF) in \
                    (0, 1, 2, 3, 4, 5, 6, 7, 8):
                # 2-source: bits11-10=10, opcode bits15-12
                opcode = (w >> 12) & 0xF
                a, b = self._fp_get(rn, is_double), \
                    self._fp_get(rm, is_double)
                ops = {0: lambda: a * b, 1: lambda: _fdiv(a, b),
                       2: lambda: a + b, 3: lambda: a - b,
                       4: lambda: _fmax(a, b), 5: lambda: _fmin(a, b),
                       6: lambda: _fmax(a, b), 7: lambda: _fmin(a, b),
                       8: lambda: -(a * b)}
                if opcode not in ops:
                    raise UnsupportedInstruction(pc, w, "FP 2-source opc")
                self._fp_set(rd, ops[opcode](), is_double)
                return True
            if ((w >> 10) & 0x1F) == 0b10000:         # 1-source
                rmode, opcode = (w >> 19) & 3, (w >> 15) & 0xF
                a = self._fp_get(rn, is_double)
                if opcode == 0 and rmode == 0:        # fmov reg
                    self._fp_set(rd, a, is_double)
                elif opcode == 1 and rmode == 0:      # fabs
                    self._fp_set(rd, abs(a), is_double)
                elif opcode == 2 and rmode == 0:      # fneg
                    self._fp_set(rd, -a, is_double)
                elif opcode == 3 and rmode == 0:      # fsqrt
                    self._fp_set(rd, math.sqrt(a) if a >= 0
                                 else float("nan"), is_double)
                elif opcode in (4, 5):                # fcvt s<->d
                    # opcode encodes target (4=single, 5=double);
                    # ftype is the source precision.
                    self._fp_set(rd, a, opcode == 5)
                elif opcode in (8, 9, 10, 11, 12, 14, 15):
                    # frint family: rmode/opcode select rounding
                    self._fp_set(rd, _frint(a, opcode, rmode), is_double)
                else:
                    raise UnsupportedInstruction(pc, w, "FP 1-source opc")
                return True
            if ((w >> 10) & 3) == 3:                  # fcsel
                cond = (w >> 12) & 15
                src = rn if self.cond_holds(cond) else rm
                self._fp_set(rd, self._fp_get(src, is_double), is_double)
                return True
            if ((w >> 10) & 0xF) == 0b1000:           # fcmp
                opcode2 = w & 31
                a = self._fp_get(rn, is_double)
                if opcode2 & 0b01000:
                    b = 0.0
                elif opcode2 in (0, 0b10000):
                    b = self._fp_get(rm, is_double)
                else:
                    raise UnsupportedInstruction(pc, w, "fcmp opcode2")
                self._fp_compare(a, b)
                return True
            if ((w >> 5) & 0x1F) == 0 and ((w >> 10) & 7) == 0b100:
                # fmov immediate: imm8 bits20-13
                imm8 = (w >> 13) & 0xFF
                self._fp_set(rd, _fp_imm8(imm8), is_double)
                return True
            raise UnsupportedInstruction(pc, w, "scalar FP encoding")

        # ---- NEON ---------------------------------------------------------
        if ((w >> 31) & 1) == 0 and ((w >> 24) & 0x1F) in \
                (0b01110, 0b01111, 0b01100, 0b01101):
            return self._neon(pc, w)
        # dup scalar (mov scalar element): 0 1 0 11110 000 imm5 00000 1
        if top == 0x5E and ((w >> 21) & 7) == 0 and \
                ((w >> 11) & 0x1F) == 0 and (w >> 10) & 1:
            imm5 = (w >> 16) & 31
            low = imm5 & 0xF
            if low == 0:
                raise UnsupportedInstruction(pc, w, "dup scalar imm5")
            size = (low & -low).bit_length() - 1
            esize = 8 << size
            index = imm5 >> (size + 1)
            elem = (self.q[rn] >> (index * esize)) & ((1 << esize) - 1)
            self.q[rd] = elem
            return True
        # scalar NEON: same encodings with bit28 set (0x5E/0x7E/0x5F/
        # 0x7F top byte).  The low lane of the vector form is the
        # scalar result; mask the destination to the element size.
        if top in (0x5E, 0x7E, 0x5F, 0x7F):
            return self._neon_scalar(pc, w)
        return False

    def _neon_scalar(self, pc, w):
        rd = w & 31
        # element size from the size/immh field of the class
        if ((w >> 24) & 0x1F) == 0b11111 and ((w >> 10) & 1) == 0:
            esize = 8 << ((w >> 22) & 3)              # by-element scalar
        elif ((w >> 24) & 0x1F) == 0b11111:           # shift imm scalar
            immh = (w >> 19) & 0xF
            if immh == 0:
                raise UnsupportedInstruction(pc, w, "scalar shift immh")
            esize = 8 << (immh.bit_length() - 1)
        else:
            size = (w >> 22) & 3
            esize = 8 << size
            # FP forms carry sz in size bit0, not the element log2
            if ((w >> 17) & 0x1F) in (0b10000, 0b11000) and \
                    ((w >> 12) & 0x1F) >= 12:
                esize = 64 if size & 1 else 32
            elif (w >> 21) & 1 and (w >> 10) & 1 and \
                    ((w >> 11) & 0x1F) >= 24:         # FP three-same
                esize = 64 if size & 1 else 32
        # clear bit28 -> vector form, Q=0
        vector_w = w & ~(1 << 28) & ~(1 << 30)
        self._neon(pc, vector_w)
        if esize < 128:
            self.q[rd] &= (1 << esize) - 1
        return True

    @staticmethod
    def _is_fp_convert(w):
        # FP<->int / fmov GP: bits20-19 rmode, bits18-16 opcode,
        # bits15-10 zero.  Distinguish from 1-source (bits14-10=10000)
        # and 2-source (bits11-10=10): those have bits15-10 != 0.
        return ((w >> 10) & 0x3F) == 0

    @staticmethod
    def _is_fp_fixed_convert(w):
        # Fixed-point scvtf/ucvtf/fcvtz*: same rmode/opcode fields,
        # bits15-10 = scale (64 - fbits), nonzero.  Only the
        # int<->FP opcodes (0,1,2,3) have fixed-point forms; the
        # 1-source class has bits14-10=10000 and opcode field 0/1 in
        # bits18-16 would alias, so exclude that pattern exactly.
        opcode = (w >> 16) & 7
        scale = (w >> 10) & 0x3F
        # fixed-point forms have bit21=0 (plain convert has bit21=1
        # and scale=0); this distinguishes them from FP 2-source
        return opcode in (0, 1, 2, 3) and scale != 0 and \
            ((w >> 21) & 1) == 0

    def _fp_convert(self, pc, w, rd, rn, is_double):
        sf = (w >> 31) & 1
        rmode, opcode = (w >> 19) & 3, (w >> 16) & 7
        scale = (w >> 10) & 0x3F      # 0 = plain, else 64-fbits
        if opcode in (2, 3) and rmode == 0:           # scvtf / ucvtf
            raw = self.get_x(rn) & (MASK64 if sf else MASK32)
            value = _sext(raw, 64 if sf else 32) if opcode == 2 else raw
            result = float(value)
            if scale:
                result = math.ldexp(result, scale - 64)
            self._fp_set(rd, result, is_double)
            return True
        if opcode in (0, 1):                          # fcvt{ns,ms,ps,zs}...
            a = self._fp_get(rn, is_double)
            if scale:
                a = math.ldexp(a, 64 - scale) if math.isfinite(a) else a
            result = _fcvt_to_int(a, rmode, opcode == 1,
                                  64 if sf else 32)
            if sf:
                self.set_x(rd, result & MASK64)
            else:
                self.set_w(rd, result & MASK32)
            return True
        if opcode == 6 and rmode == 0:                # fmov GP <- FP
            if is_double:
                self.set_x(rd, self.q[rn] & MASK64)
            else:
                self.set_w(rd, self.q[rn] & MASK32)
            return True
        if opcode == 7 and rmode == 0:                # fmov FP <- GP
            if is_double:
                self.q[rd] = self.get_x(rn)
            else:
                self.q[rd] = self.get_x(rn) & MASK32
            return True
        if opcode == 7 and rmode == 1 and is_double and sf:
            # fmov d[top] <- x (insert into upper half)
            self.q[rd] = (self.q[rd] & MASK32) | (self.get_x(rn) << 32) \
                & MASK128
            self.q[rd] = (self.q[rd] & MASK32) | \
                ((self.get_x(rn) & MASK32) << 32)
            return True
        raise UnsupportedInstruction(pc, w, "FP convert opcode")

    def _fp_compare(self, a, b):
        if math.isnan(a) or math.isnan(b):
            self.n, self.z, self.c, self.v = 0, 0, 1, 1
        elif a == b:
            self.n, self.z, self.c, self.v = 0, 1, 1, 0
        elif a < b:
            self.n, self.z, self.c, self.v = 1, 0, 0, 0
        else:
            self.n, self.z, self.c, self.v = 0, 0, 1, 0

    # ======================================================================
    def _neon(self, pc, w):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        q_bit, u_bit = (w >> 30) & 1, (w >> 29) & 1
        cls = (w >> 24) & 0x1F
        datasize = 128 if q_bit else 64
        dmask = (1 << datasize) - 1

        def unsupported(why="NEON"):
            raise UnsupportedInstruction(pc, w, why)

        # cls 01111: modified immediate / shift-by-immediate /
        # by-element, distinguished by bit10 and immh (bits22-19)
        if cls == 0b01111 and ((w >> 10) & 1) == 0:
            return self._neon_by_element(pc, w, q_bit, u_bit, rd, rn)
        if cls == 0b01111 and ((w >> 19) & 0xF) != 0:
            return self._neon_shift_imm(pc, w, q_bit, u_bit, rd, rn)
        # modified immediate: 0 Q op 01111 00000 abc cmode 01 defgh Rd
        if cls == 0b01111:
            if ((w >> 19) & 0x1F) != 0 or ((w >> 10) & 3) != 1:
                unsupported("NEON modified-imm fixed bits")
            op = u_bit
            abc, cmode = (w >> 16) & 7, (w >> 12) & 0xF
            defgh = (w >> 5) & 31
            imm8 = (abc << 5) | defgh
            imm64 = _expand_neon_imm(op, cmode, imm8)
            if imm64 is None:
                unsupported("NEON modified-imm cmode/op")
            imm = imm64 | (imm64 << 64) if datasize == 128 else imm64
            # operation select (cmode:op) per ARM table
            key = (cmode, op)
            if cmode == 0b1110 or cmode == 0b1111 or \
                    (cmode & 0b1001) == 0b1000 or (cmode & 1) == 0 and \
                    cmode < 0b1100:
                operation = "movi" if op == 0 else "mvni"
                if cmode == 0b1110:
                    operation = "movi"
                if cmode == 0b1111:
                    operation = "movi"
            else:
                operation = "movi" if op == 0 else "mvni"
            # ORR/BIC immediate forms: cmode<0>=1 (except 110x/111x)
            if cmode & 1 and cmode not in (0b1101, 0b1111):
                operation = "orr" if op == 0 else "bic"
            if operation == "movi":
                result = imm
            elif operation == "mvni":
                result = ~imm
            elif operation == "orr":
                result = self.q[rd] | imm
            else:
                result = self.q[rd] & ~imm
            self.q[rd] = result & dmask
            return True

        # load/store structure: cls 01100 multi, 01101 single
        if cls in (0b01100, 0b01101):
            return self._neon_ls(pc, w, cls)

        # cls == 01110 from here
        # EXT: 0 Q 1 01110 000 Rm 0 imm4 0 Rn Rd
        if u_bit and ((w >> 21) & 7) == 0 and ((w >> 15) & 1) == 0 and \
                ((w >> 10) & 1) == 0:
            imm4 = (w >> 11) & 0xF
            if not q_bit and imm4 >= 8:
                unsupported("EXT index")
            concat = ((self.q[rm] & dmask) << datasize) | \
                (self.q[rn] & dmask)
            self.q[rd] = (concat >> (imm4 * 8)) & dmask
            return True

        # sdot/udot: 0 Q U 01110 10 0 Rm 10010 1 Rn Rd
        if ((w >> 22) & 3) == 2 and ((w >> 21) & 1) == 0 and \
                ((w >> 11) & 0x1F) == 0b10010 and (w >> 10) & 1:
            datasize = 128 if q_bit else 64
            a_bytes = self._lanes(self.q[rn], 8, datasize)
            b_bytes = self._lanes(self.q[rm], 8, datasize)
            acc = self._lanes(self.q[rd], 32, datasize)
            out = []
            for lane in range(datasize // 32):
                total = _sext(acc[lane], 32)
                for k in range(4):
                    x = a_bytes[lane * 4 + k]
                    y = b_bytes[lane * 4 + k]
                    if not u_bit:
                        x, y = _sext(x, 8), _sext(y, 8)
                    total += x * y
                out.append(total & MASK32)
            self.q[rd] = self._pack_lanes(out, 32, datasize)
            return True
        # three-same: 0 Q U 01110 size 1 Rm opcode 1 Rn Rd
        if (w >> 21) & 1 and (w >> 10) & 1:
            size = (w >> 22) & 3
            opcode = (w >> 11) & 0x1F
            return self._neon_three_same(pc, w, q_bit, u_bit, size,
                                         opcode, rd, rn, rm)
        # permute: 0 Q 0 01110 size 0 Rm 0 opcode 10 Rn Rd
        if not u_bit and ((w >> 21) & 1) == 0 and \
                ((w >> 10) & 3) == 2 and ((w >> 15) & 1) == 0:
            size = (w >> 22) & 3
            opcode = (w >> 12) & 7
            return self._neon_permute(pc, w, q_bit, size, opcode,
                                      rd, rn, rm)
        # copy (dup/ins/umov/smov): 0 Q op 01110 000 imm5 opcode 1 Rn Rd
        if ((w >> 21) & 7) == 0 and (w >> 10) & 1:
            imm5 = (w >> 16) & 31
            opcode = (w >> 11) & 0x1F
            return self._neon_copy(pc, w, q_bit, u_bit, imm5, opcode,
                                   rd, rn)
        # two-register misc: 0 Q U 01110 size 10000 opcode 10 Rn Rd
        if ((w >> 17) & 0x1F) == 0b10000 and ((w >> 10) & 3) == 2:
            return self._neon_two_reg(pc, w, q_bit, u_bit, rd, rn)
        # across-lanes reduction: ... size 11000 opcode 10 Rn Rd
        if ((w >> 17) & 0x1F) == 0b11000 and ((w >> 10) & 3) == 2:
            return self._neon_reduction(pc, w, q_bit, u_bit, rd, rn)
        # three-different / tbl: bit21 set (three-diff) or tbl form,
        # bits11-10 = 00
        if ((w >> 10) & 3) == 0:
            return self._neon_three_diff(pc, w, q_bit, u_bit, rd, rn, rm)
        unsupported()

    # -- NEON lane helpers --------------------------------------------------
    @staticmethod
    def _lanes(value, esize, datasize):
        emask = (1 << esize) - 1
        return [(value >> (i * esize)) & emask
                for i in range(datasize // esize)]

    @staticmethod
    def _pack_lanes(values, esize, datasize):
        result = 0
        for i, val in enumerate(values[:datasize // esize]):
            result |= (val & ((1 << esize) - 1)) << (i * esize)
        return result

    @staticmethod
    def _sat(value, esize, signed):
        if signed:
            lo, hi = -(1 << (esize - 1)), (1 << (esize - 1)) - 1
        else:
            lo, hi = 0, (1 << esize) - 1
        return max(lo, min(hi, value)) & ((1 << esize) - 1)

    def _neon_shift_imm(self, pc, w, q_bit, u_bit, rd, rn):
        immh, immb = (w >> 19) & 0xF, (w >> 16) & 7
        opcode = (w >> 11) & 0x1F
        imm = (immh << 3) | immb
        esize = 8 << (immh.bit_length() - 1)
        datasize = 128 if q_bit else 64
        # widening (sshll/ushll): source lanes are half the dest size;
        # q selects the high half of the source register
        if opcode == 20:                              # sshll/ushll
            # immh encodes the source lane size; dest lanes double
            src_esize = esize
            dst_esize = esize * 2
            shift = imm - src_esize
            src = self.q[rn] >> (64 if q_bit else 0)
            vals = self._lanes(src, src_esize, 64)
            out = []
            for v in vals:
                sv = _sext(v, src_esize) if not u_bit else v
                out.append((sv << shift) & ((1 << dst_esize) - 1))
            self.q[rd] = self._pack_lanes(out, dst_esize, 128)
            return True
        # narrowing: shrn/sqshrn/uqshrn/sqrshrn/uqrshrn/sqshrun
        if opcode in (16, 17, 18, 19):
            dst_esize = esize // 2
            shift = esize - imm
            vals = self._lanes(self.q[rn], esize, 128)
            out = []
            for v in vals:
                if opcode == 16:                      # shrn (truncate)
                    r = (v >> shift) if shift >= 0 else v << -shift
                    out.append(r & ((1 << dst_esize) - 1))
                    continue
                # saturating narrowing; rounding for op19 (sqrshrn/
                # uqrshrn), op17 = sqshrun (signed->unsigned)
                if opcode == 17:
                    sv, signed_out = _sext(v, esize), False
                elif u_bit:
                    sv, signed_out = v, False
                else:
                    sv, signed_out = _sext(v, esize), True
                if opcode == 19 and shift > 0:
                    sv += 1 << (shift - 1)
                r = sv >> shift if shift >= 0 else sv << -shift
                out.append(self._sat(r, dst_esize, signed_out))
            packed = self._pack_lanes(out, dst_esize, 64)
            if q_bit:                                 # *2 form: high half
                self.q[rd] = (self.q[rd] & MASK64) | (packed << 64)
            else:
                self.q[rd] = packed
            return True
        # fixed-point converts by immediate: scvtf/ucvtf (op28),
        # fcvtzs/fcvtzu (op31); esize 32/64 from immh
        if opcode in (28, 31):
            if esize not in (32, 64):
                raise UnsupportedInstruction(pc, w, "NEON fcvt imm esize")
            is_double = esize == 64
            fbits = 2 * esize - imm
            vals = self._lanes(self.q[rn], esize, datasize)
            out = []
            for v in vals:
                if opcode == 28:
                    iv = _sext(v, esize) if not u_bit else v
                    fv = math.ldexp(float(iv), -fbits)
                    out.append(_fp_to_bits(fv, is_double))
                else:
                    fv = _bits_to_fp(v, is_double)
                    if math.isfinite(fv):
                        fv = math.ldexp(fv, fbits)
                    out.append(_fcvt_to_int(fv, 3, bool(u_bit), esize)
                               & ((1 << esize) - 1))
            self.q[rd] = self._pack_lanes(out, esize, datasize)
            return True
        # regular shift-by-immediate
        if opcode in (0, 2, 4, 6, 8):                 # right shifts
            shift = 2 * esize - imm
        elif opcode in (10, 12, 14):                  # left shifts
            shift = imm - esize
        else:
            raise UnsupportedInstruction(
                pc, w, f"NEON shift-imm opcode {opcode}")
        if shift < 0 or shift >= esize and opcode not in (12, 14):
            # saturating left shifts allow shift == esize-? ; the
            # encoding guarantees 0 <= shift < esize for the rest
            if shift < 0:
                raise UnsupportedInstruction(pc, w, "NEON shift amount")
        vals = self._lanes(self.q[rn], esize, datasize)
        acc = self._lanes(self.q[rd], esize, datasize)
        out = []
        for i, v in enumerate(vals):
            sv = _sext(v, esize)
            if opcode == 0:                           # sshr/ushr
                r = sv >> shift if not u_bit else v >> shift
            elif opcode == 2:                         # ssra/usra
                r = acc[i] + (sv >> shift if not u_bit else v >> shift)
            elif opcode == 4:                         # srshr/urshr
                rnd = 1 << (shift - 1) if shift else 0
                r = (sv + rnd) >> shift if not u_bit else \
                    (v + rnd) >> shift
            elif opcode == 6:                         # srsra/ursra
                rnd = 1 << (shift - 1) if shift else 0
                r = acc[i] + ((sv + rnd) >> shift if not u_bit
                              else (v + rnd) >> shift)
            elif opcode == 8:                         # sri
                keep = (1 << (esize - shift)) - 1 if shift else \
                    (1 << esize) - 1
                r = (acc[i] & (keep << shift)) | (v >> shift)
            elif opcode == 10 and not u_bit:          # shl
                r = v << shift
            elif opcode == 10 and u_bit:              # sli
                keep = (1 << shift) - 1
                r = (acc[i] & keep) | (v << shift)
            elif opcode == 12:                        # sqshl/uqshl imm
                if u_bit:
                    r = self._sat(v << shift, esize, False)
                    out.append(r)
                    continue
                r = self._sat(sv << shift, esize, True)
                out.append(r)
                continue
            elif opcode == 14:                        # sqshlu (s->u)
                r = self._sat(sv << shift, esize, False)
                out.append(r)
                continue
            else:
                raise UnsupportedInstruction(pc, w, "NEON shift-imm")
            out.append(r & ((1 << esize) - 1))
        self.q[rd] = self._pack_lanes(out, esize, datasize)
        return True

    def _neon_by_element(self, pc, w, q_bit, u_bit, rd, rn):
        size = (w >> 22) & 3
        esize = 8 << size
        datasize = 128 if q_bit else 64
        l_bit, m_bit, h_bit = (w >> 21) & 1, (w >> 20) & 1, (w >> 11) & 1
        opcode = (w >> 12) & 0xF
        if size == 1:                                 # h lanes
            index = (h_bit << 2) | (l_bit << 1) | m_bit
            rm = (w >> 16) & 0xF
        elif size == 2:                               # s lanes
            index = (h_bit << 1) | l_bit
            rm = ((w >> 16) & 0xF) | (m_bit << 4)
        elif size == 3:                               # d lanes
            index = h_bit
            rm = ((w >> 16) & 0xF) | (m_bit << 4)
        else:
            raise UnsupportedInstruction(pc, w, "by-element size")
        elem = (self.q[rm] >> (index * esize)) & ((1 << esize) - 1)
        vals = self._lanes(self.q[rn], esize, datasize)
        acc = self._lanes(self.q[rd], esize, datasize)
        is_double = esize == 64
        out = []
        for i, v in enumerate(vals):
            if opcode in (1, 5, 9) and not u_bit and size >= 2:
                fa = _bits_to_fp(v, is_double)
                fb = _bits_to_fp(elem, is_double)
                if opcode == 9:                       # fmul by element
                    r = fa * fb
                elif opcode == 1:                     # fmla
                    r = _bits_to_fp(acc[i], is_double) + fa * fb
                else:                                 # fmls
                    r = _bits_to_fp(acc[i], is_double) - fa * fb
                out.append(_fp_to_bits(r, is_double))
            elif opcode == 8 and not u_bit:           # mul by element
                out.append((v * elem) & ((1 << esize) - 1))
            elif opcode in (0, 4) and u_bit:          # mla/mls
                delta = v * elem
                r = acc[i] - delta if opcode == 4 else acc[i] + delta
                out.append(r & ((1 << esize) - 1))
            elif opcode in (12, 13) and not u_bit:    # sqdmulh/sqrdmulh
                prod = _sext(v, esize) * _sext(elem, esize) * 2
                if opcode == 13:
                    prod += 1 << (esize - 1)
                out.append(self._sat(prod >> esize, esize, True))
            elif opcode in (2, 6, 10) and u_bit:
                # smlal/umlal (2/6?) long by element not modelled
                raise UnsupportedInstruction(
                    pc, w, "long by-element NEON")
            else:
                raise UnsupportedInstruction(
                    pc, w, f"by-element opcode {opcode} u={u_bit}")
        self.q[rd] = self._pack_lanes(out, esize, datasize)
        return True

    def _neon_two_reg(self, pc, w, q_bit, u_bit, rd, rn):
        size = (w >> 22) & 3
        opcode = (w >> 12) & 0x1F
        datasize = 128 if q_bit else 64
        esize = 8 << size
        vals = self._lanes(self.q[rn], esize, datasize)

        def pack(out, es=esize, ds=datasize):
            self.q[rd] = self._pack_lanes(out, es, ds)
            return True

        # narrowing xtn/sqxtn/uqxtn/sqxtun: source lanes double size
        if opcode in (18, 20, 21):
            src_esize = esize * 2
            src = self._lanes(self.q[rn], src_esize, 128)
            out = []
            for v in src:
                if opcode == 18:                      # xtn
                    out.append(v & ((1 << esize) - 1))
                elif opcode == 21:                    # sqxtun
                    out.append(self._sat(_sext(v, src_esize),
                                         esize, False))
                elif u_bit:                           # uqxtn
                    out.append(self._sat(v, esize, False))
                else:                                 # sqxtn
                    out.append(self._sat(_sext(v, src_esize),
                                         esize, True))
            packed = self._pack_lanes(out, esize, 64)
            if q_bit:
                self.q[rd] = (self.q[rd] & MASK64) | (packed << 64)
            else:
                self.q[rd] = packed
            return True
        # fcvtl/fcvtn (+2): s<->d widening/narrowing
        if opcode in (22, 23):
            if opcode == 23:                          # fcvtl: 2s -> 2d
                src = self.q[rn] >> (64 if q_bit else 0)
                lanes = self._lanes(src, 32, 64)
                out = [_fp_to_bits(_bits_to_fp(v, False), True)
                       for v in lanes]
                self.q[rd] = self._pack_lanes(out, 64, 128)
            else:                                     # fcvtn: 2d -> 2s
                lanes = self._lanes(self.q[rn], 64, 128)
                out = [_fp_to_bits(_bits_to_fp(v, True), False)
                       for v in lanes]
                packed = self._pack_lanes(out, 32, 64)
                if q_bit:
                    self.q[rd] = (self.q[rd] & MASK64) | (packed << 64)
                else:
                    self.q[rd] = packed
            return True
        # integer compares against zero
        if opcode in (8, 9, 10):
            out = []
            for v in vals:
                sv = _sext(v, esize)
                if opcode == 8:                       # cmgt/cmge #0
                    hit = sv >= 0 if u_bit else sv > 0
                elif opcode == 9:                     # cmeq/cmle #0
                    hit = sv <= 0 if u_bit else sv == 0
                else:                                 # cmlt #0
                    if u_bit:
                        raise UnsupportedInstruction(pc, w, "cmlt U")
                    hit = sv < 0
                out.append((1 << esize) - 1 if hit else 0)
            return pack(out)
        # FP compares against zero / fabs/fneg (size = 2+sz)
        if opcode in (12, 13, 14, 15) and size >= 2:
            is_double = size == 3
            fesize = 64 if is_double else 32
            fvals = self._lanes(self.q[rn], fesize, datasize)
            out = []
            for v in fvals:
                fa = _bits_to_fp(v, is_double)
                if opcode == 15:                      # fabs/fneg
                    out.append(_fp_to_bits(
                        -fa if u_bit else abs(fa), is_double))
                    continue
                if opcode == 12:                      # fcmgt/fcmge #0
                    hit = fa >= 0 if u_bit else fa > 0
                elif opcode == 13:                    # fcmeq/fcmle #0
                    hit = fa <= 0 if u_bit else fa == 0
                else:                                 # fcmlt #0
                    hit = fa < 0
                if math.isnan(fa):
                    hit = False
                out.append((1 << fesize) - 1 if hit else 0)
            return pack(out, fesize)
        # rev64/rev32/rev16, cnt/not, cls/clz, abs/neg, sqabs/sqneg
        if opcode == 0 and size == 0:
            group = 32 if u_bit else 64               # rev32/rev64
            raw = (self.q[rn] & ((1 << datasize) - 1)) \
                .to_bytes(datasize // 8, "little")
            out = bytearray()
            for i in range(0, len(raw), group // 8):
                out += raw[i:i + group // 8][::-1]
            self.q[rd] = int.from_bytes(out, "little")
            return True
        if opcode == 1 and size == 0 and not u_bit:   # rev16
            raw = (self.q[rn] & ((1 << datasize) - 1)) \
                .to_bytes(datasize // 8, "little")
            out = bytearray()
            for i in range(0, len(raw), 2):
                out += raw[i:i + 2][::-1]
            self.q[rd] = int.from_bytes(out, "little")
            return True
        if opcode == 5 and size == 0:                 # cnt / not(mvn)
            if u_bit:
                self.q[rd] = ~self.q[rn] & ((1 << datasize) - 1)
            else:
                out = [bin(v).count("1") for v in
                       self._lanes(self.q[rn], 8, datasize)]
                return pack(out, 8)
            return True
        if opcode == 4:                               # cls/clz
            out = []
            for v in vals:
                if u_bit:                             # clz
                    out.append(esize - v.bit_length() if v else esize)
                else:                                 # cls
                    sign = (v >> (esize - 1)) & 1
                    count = 0
                    for i in range(esize - 2, -1, -1):
                        if ((v >> i) & 1) == sign:
                            count += 1
                        else:
                            break
                    out.append(count)
            return pack(out)
        if opcode == 11:                              # abs/neg
            out = []
            for v in vals:
                sv = _sext(v, esize)
                r = -sv if u_bit else abs(sv)
                out.append(r & ((1 << esize) - 1))
            return pack(out)
        if opcode == 7:                               # sqabs/sqneg
            out = [self._sat(abs(_sext(v, esize)) if not u_bit
                             else -_sext(v, esize), esize, True)
                   for v in vals]
            return pack(out)
        # FP converts / frint / fsqrt / frecpe / frsqrte
        # size bit0 = sz for op24-27,29(scvtf); size=2+sz for op29
        # frecpe and op31 fsqrt (distinguished by size>=2)
        if opcode in (24, 25, 26, 27, 29, 31):
            if opcode == 29 and size >= 2:            # frecpe/frsqrte
                is_double = size == 3
                fesize = 64 if is_double else 32
                fvals = self._lanes(self.q[rn], fesize, datasize)
                out = []
                for v in fvals:
                    fa = _bits_to_fp(v, is_double)
                    if u_bit:                         # frsqrte
                        r = 1.0 / math.sqrt(fa) if fa > 0 else \
                            float("inf") if fa == 0 else float("nan")
                    else:                             # frecpe
                        r = _fdiv(1.0, fa)
                    out.append(_fp_to_bits(r, is_double))
                return pack(out, fesize)
            if opcode == 31:                          # fsqrt
                is_double = size == 3
                fesize = 64 if is_double else 32
                fvals = self._lanes(self.q[rn], fesize, datasize)
                out = [_fp_to_bits(
                    math.sqrt(_bits_to_fp(v, is_double))
                    if _bits_to_fp(v, is_double) >= 0 else float("nan"),
                    is_double) for v in fvals]
                return pack(out, fesize)
            is_double = bool(size & 1)
            fesize = 64 if is_double else 32
            fvals = self._lanes(self.q[rn], fesize, datasize)
            out = []
            for v in fvals:
                fa = _bits_to_fp(v, is_double)
                if opcode == 29:                      # scvtf/ucvtf
                    iv = _sext(v, fesize) if not u_bit else v
                    out.append(_fp_to_bits(float(iv), is_double))
                elif opcode in (24, 25):              # frint n/m/p/z
                    mode = {(24, 0): "n", (25, 0): "m",
                            (24, 1): "p", (25, 1): "z"}[
                                (opcode, size >> 1)]
                    out.append(_fp_to_bits(
                        _frint(fa, {"n": 8, "m": 9, "p": 10,
                                    "z": 11}[mode], 0), is_double))
                else:                                 # fcvt to int
                    # op26: n (size<2) ; op27: m (size<2), z (size>=2)
                    if opcode == 26:
                        rmode = 0
                    elif size >= 2:
                        rmode = 3
                    else:
                        rmode = 1
                    # fcvtnu/fcvtmu/fcvtzu are the U forms; fcvtps
                    # is op26 size>=2 (rmode p)
                    if opcode == 26 and size >= 2:
                        rmode = 2
                    out.append(_fcvt_to_int(fa, rmode, bool(u_bit),
                                            fesize)
                               & ((1 << fesize) - 1))
            return pack(out, fesize)
        raise UnsupportedInstruction(
            pc, w, f"NEON two-reg opcode {opcode} size {size} u={u_bit}")

    def _neon_reduction(self, pc, w, q_bit, u_bit, rd, rn):
        size = (w >> 22) & 3
        opcode = (w >> 12) & 0x1F
        datasize = 128 if q_bit else 64
        esize = 8 << size
        if opcode in (12, 15):                        # fmaxnmv/fmaxv...
            is_double = bool(size & 1)
            fesize = 64 if is_double else 32
            fvals = [_bits_to_fp(v, is_double) for v in
                     self._lanes(self.q[rn], fesize, datasize)]
            want_min = bool(size >> 1)
            result = fvals[0]
            for fa in fvals[1:]:
                result = _fmin(result, fa) if want_min else \
                    _fmax(result, fa)
            self.q[rd] = _fp_to_bits(result, is_double)
            return True
        vals = self._lanes(self.q[rn], esize, datasize)
        if opcode == 27 and not u_bit:                # addv
            result = sum(vals) & ((1 << esize) - 1)
        elif opcode == 10:                            # smaxv/umaxv
            if u_bit:
                result = max(vals)
            else:
                result = max(_sext(v, esize) for v in vals) \
                    & ((1 << esize) - 1)
        elif opcode == 26:                            # sminv/uminv
            if u_bit:
                result = min(vals)
            else:
                result = min(_sext(v, esize) for v in vals) \
                    & ((1 << esize) - 1)
        else:
            raise UnsupportedInstruction(
                pc, w, f"NEON reduction opcode {opcode}")
        self.q[rd] = result
        return True

    def _neon_three_diff(self, pc, w, q_bit, u_bit, rd, rn, rm):
        size = (w >> 22) & 3
        opcode = (w >> 12) & 0xF
        datasize = 128 if q_bit else 64
        # tbl/tbx: size=0, bit21=0, len bits14-13, op bit12
        if size == 0 and ((w >> 21) & 1) == 0:
            length = ((w >> 13) & 3) + 1
            table = b"".join(
                (self.q[(rn + i) % 32] & MASK128).to_bytes(16, "little")
                for i in range(length))
            indices = self._lanes(self.q[rm], 8, datasize)
            acc = self._lanes(self.q[rd], 8, datasize)
            out = []
            for i, idx in enumerate(indices):
                if idx < len(table):
                    out.append(table[idx])
                elif opcode & 1:                      # tbx: keep dest
                    out.append(acc[i])
                else:                                 # tbl: zero
                    out.append(0)
            self.q[rd] = self._pack_lanes(out, 8, datasize)
            return True
        # widening/narrowing three-different: source esize = 8<<size,
        # dest esize double (long/wide) or half (narrowing addhn)
        src_esize = 8 << size
        dst_esize = src_esize * 2
        a_src = self.q[rn] >> (64 if q_bit else 0)
        b_src = self.q[rm] >> (64 if q_bit else 0)
        a_vals = self._lanes(a_src, src_esize, 64)
        b_vals = self._lanes(b_src, src_esize, 64)
        acc = self._lanes(self.q[rd], dst_esize, 128)

        def ext(v, signed):
            return _sext(v, src_esize) if signed else v

        out = []
        if opcode in (0, 2, 12, 8, 10, 14):           # long add/sub/mul
            signed = not u_bit
            for i, (x, y) in enumerate(zip(a_vals, b_vals)):
                ex, ey = ext(x, signed), ext(y, signed)
                if opcode == 0:
                    r = ex + ey
                elif opcode == 2:
                    r = ex - ey
                elif opcode == 12:
                    r = ex * ey
                elif opcode == 8:                     # smlal/umlal
                    r = _sext(acc[i], dst_esize) + ex * ey \
                        if signed else acc[i] + ex * ey
                elif opcode == 10:                    # smlsl/umlsl
                    r = _sext(acc[i], dst_esize) - ex * ey \
                        if signed else acc[i] - ex * ey
                else:                                 # sqdmlal/sqdmull
                    r = ex * ey * 2
                    if u_bit:
                        raise UnsupportedInstruction(
                            pc, w, "three-diff opcode 14 U")
                    r = self._sat(r, dst_esize, True)
                    out.append(r)
                    continue
                out.append(r & ((1 << dst_esize) - 1))
            self.q[rd] = self._pack_lanes(out, dst_esize, 128)
            return True
        if opcode in (1, 3):                          # saddw/usubw...
            signed = not u_bit
            a_wide = self._lanes(self.q[rn], dst_esize, 128)
            for i, (x, y) in enumerate(zip(a_wide, b_vals)):
                ex = _sext(x, dst_esize) if signed else x
                ey = ext(y, signed)
                r = ex + ey if opcode == 1 else ex - ey
                out.append(r & ((1 << dst_esize) - 1))
            self.q[rd] = self._pack_lanes(out, dst_esize, 128)
            return True
        if opcode in (4, 6):                          # addhn/subhn (+r)
            a_wide = self._lanes(self.q[rn], dst_esize, 128)
            b_wide = self._lanes(self.q[rm], dst_esize, 128)
            rounding = 1 << (src_esize - 1) if u_bit else 0
            for x, y in zip(a_wide, b_wide):
                total = x + y if opcode == 4 else x - y
                out.append(((total + rounding) >> src_esize)
                           & ((1 << src_esize) - 1))
            packed = self._pack_lanes(out, src_esize, 64)
            if q_bit:
                self.q[rd] = (self.q[rd] & MASK64) | (packed << 64)
            else:
                self.q[rd] = packed
            return True
        raise UnsupportedInstruction(
            pc, w, f"NEON three-diff opcode {opcode}")

    def _neon_three_same(self, pc, w, q_bit, u_bit, size, opcode,
                         rd, rn, rm):
        datasize = 128 if q_bit else 64
        dmask = (1 << datasize) - 1
        a, b = self.q[rn] & dmask, self.q[rm] & dmask

        def lanes(esize):
            count = datasize // esize
            emask = (1 << esize) - 1
            return ([(a >> (i * esize)) & emask for i in range(count)],
                    [(b >> (i * esize)) & emask for i in range(count)],
                    emask)

        def pack(values, esize):
            result = 0
            for i, val in enumerate(values):
                result |= (val & ((1 << esize) - 1)) << (i * esize)
            self.q[rd] = result & dmask
            return True

        # FP three-same: opcode 11000..11111, size = (sub/min, sz).
        # Verified against clang-assembled encodings (fsub is
        # size=2,u=0 -- the subtract selector is size bit1, not U).
        if opcode >= 0b11000:
            is_double = size & 1
            sub = size >> 1
            esize = 64 if is_double else 32
            av, bv, _ = lanes(esize)
            acc = self.q[rd] & dmask
            # pairwise forms concatenate both source registers
            pair_vals = None
            if (opcode, u_bit) in ((0b11010, 1), (0b11110, 1)):
                pair_vals = [_bits_to_fp(v, is_double)
                             for v in av + bv]
            out = []
            for i in range(len(av)):
                fa = _bits_to_fp(av[i], is_double)
                fb = _bits_to_fp(bv[i], is_double)
                fc = _bits_to_fp((acc >> (i * esize))
                                 & ((1 << esize) - 1), is_double)
                if opcode == 0b11000:                 # fmaxnm/fminnm
                    if u_bit:
                        raise UnsupportedInstruction(pc, w, "fmaxnm U")
                    val = _fmin(fa, fb) if sub else _fmax(fa, fb)
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11001:               # fmla/fmls
                    if u_bit:
                        raise UnsupportedInstruction(pc, w, "fmla U")
                    val = fc - fa * fb if sub else fc + fa * fb
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11010 and not u_bit:  # fadd/fsub
                    val = fa - fb if sub else fa + fb
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11010 and u_bit:     # faddp
                    if sub:
                        raise UnsupportedInstruction(pc, w, "faddp sub")
                    val = pair_vals[2 * i] + pair_vals[2 * i + 1]
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11011:               # fmulx/fmul
                    if sub:
                        raise UnsupportedInstruction(pc, w, "fmul sub")
                    if u_bit:
                        val = fa * fb
                    else:                             # fmulx: 0*inf -> 2
                        val = 2.0 if (fa == 0 and math.isinf(fb)) or \
                            (fb == 0 and math.isinf(fa)) else fa * fb
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11100:               # fcmeq/fcmge/fcmgt
                    if not u_bit and not sub:
                        hit = fa == fb
                    elif u_bit and not sub:
                        hit = fa >= fb
                    elif u_bit and sub:
                        hit = fa > fb
                    else:
                        raise UnsupportedInstruction(pc, w, "fcm form")
                    if math.isnan(fa) or math.isnan(fb):
                        hit = False
                    out.append((1 << esize) - 1 if hit else 0)
                elif opcode == 0b11110 and not u_bit:  # fmax/fmin
                    val = _fmin(fa, fb) if sub else _fmax(fa, fb)
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11110 and u_bit:     # fmaxp/fminp
                    x, y = pair_vals[2 * i], pair_vals[2 * i + 1]
                    val = _fmin(x, y) if sub else _fmax(x, y)
                    out.append(_fp_to_bits(val, is_double))
                elif opcode == 0b11111:               # frecps/frsqrts/fdiv
                    if u_bit and not sub:
                        val = _fdiv(fa, fb)
                    elif not u_bit and not sub:
                        val = 2.0 - fa * fb           # frecps
                    elif not u_bit and sub:
                        val = (3.0 - fa * fb) / 2.0   # frsqrts
                    else:
                        raise UnsupportedInstruction(pc, w, "fdiv form")
                    out.append(_fp_to_bits(val, is_double))
                else:
                    raise UnsupportedInstruction(
                        pc, w, f"FP NEON opcode {opcode:05b}")
            return pack(out, esize)

        # logical: opcode 00011, size selects op
        if opcode == 0b00011:
            # (size, U) measured from clang encodings:
            # and 00/0, bic 01/0, orr 10/0, orn 11/0,
            # eor 00/1, bsl 01/1, bit 10/1, bif 11/1
            table = {(0, 0): a & b, (1, 0): a & ~b,
                     (2, 0): a | b, (3, 0): a | ~b,
                     (0, 1): a ^ b,
                     (1, 1): None, (2, 1): None, (3, 1): None}
            result = table.get((size, u_bit))
            if result is None:
                # bsl/bit/bif need destination as third operand
                c = self.q[rd] & dmask
                if (size, u_bit) == (1, 1):           # bsl
                    result = (a & c) | (b & ~c)
                elif (size, u_bit) == (2, 1):         # bit
                    result = (c & ~b) | (a & b)
                elif (size, u_bit) == (3, 1):         # bif
                    result = (c & b) | (a & ~b)
                else:
                    raise UnsupportedInstruction(pc, w, "NEON logical")
            self.q[rd] = result & dmask
            return True

        esize = 8 << size
        if opcode == 0b10000:                         # add/sub vector
            av, bv, emask = lanes(esize)
            if u_bit:
                out = [(x - y) & emask for x, y in zip(av, bv)]
            else:
                out = [(x + y) & emask for x, y in zip(av, bv)]
            return pack(out, esize)
        if opcode in (0b10011, 0b10010) and size != 3:
            # mul/pmul (10011), mla/mls (10010)
            av, bv, emask = lanes(esize)
            acc = self.q[rd] & dmask
            out = []
            for i, (x, y) in enumerate(zip(av, bv)):
                if opcode == 0b10011 and u_bit:       # pmul (8b only)
                    if size != 0:
                        raise UnsupportedInstruction(pc, w, "pmul size")
                    r = 0
                    for bit in range(8):
                        if (y >> bit) & 1:
                            r ^= x << bit
                    for bit in range(14, 7, -1):
                        if (r >> bit) & 1:
                            r ^= 0x11D << (bit - 8)
                    out.append(r & 0xFF)
                elif opcode == 0b10011:
                    out.append((x * y) & emask)
                else:
                    cur = (acc >> (i * esize)) & emask
                    out.append((cur - x * y) & emask if u_bit
                               else (cur + x * y) & emask)
            return pack(out, esize)
        av, bv, emask = lanes(esize)
        acc = self.q[rd] & dmask
        acc_vals = [(acc >> (i * esize)) & emask
                    for i in range(len(av))]

        def signed(v):
            return _sext(v, esize)

        out = []
        if opcode in (0, 2):                          # shadd/srhadd (+u)
            for x, y in zip(av, bv):
                if u_bit:
                    total = x + y
                else:
                    total = signed(x) + signed(y)
                r = total >> 1
                if opcode == 2:                       # rounding halving
                    r = (total + 1) >> 1
                out.append(r & emask)
            return pack(out, esize)
        if opcode in (1, 5):                          # sqadd/uqadd/sqsub
            for x, y in zip(av, bv):
                if opcode == 1:
                    r = (x + y) if u_bit else signed(x) + signed(y)
                else:
                    r = (x - y) if u_bit else signed(x) - signed(y)
                out.append(self._sat(r, esize, not u_bit))
            return pack(out, esize)
        if opcode in (6, 7, 17):                      # compares
            for x, y in zip(av, bv):
                if opcode == 17 and not u_bit:        # cmtst
                    hit = (x & y) != 0
                elif opcode == 17:                    # cmeq
                    hit = x == y
                elif opcode == 6:                     # cmgt/cmhi
                    hit = x > y if u_bit else signed(x) > signed(y)
                else:                                 # cmge/cmhs
                    hit = x >= y if u_bit else signed(x) >= signed(y)
                out.append(emask if hit else 0)
            return pack(out, esize)
        if opcode in (8, 9, 10, 11):                  # shift by register
            for x, y in zip(av, bv):
                shift = _sext(y & 0xFF, 8)
                if opcode == 8:                       # sshl/ushl
                    if shift >= 0:
                        r = x << shift
                    elif u_bit:
                        r = x >> -shift
                    else:
                        r = signed(x) >> -shift
                    out.append(r & emask)
                elif opcode == 10:                    # srshl/urshl
                    if shift >= 0:
                        r = x << shift
                    else:
                        rnd = 1 << (-shift - 1)
                        r = ((x + rnd) >> -shift) if u_bit else \
                            ((signed(x) + rnd) >> -shift)
                    out.append(r & emask)
                else:                                 # sqshl/uqshl (+r)
                    if shift >= 0:
                        base = x if u_bit else signed(x)
                        r = base << shift
                    else:
                        if opcode == 11:              # rounding
                            rnd = 1 << (-shift - 1)
                            base = (x + rnd) if u_bit else \
                                (signed(x) + rnd)
                        else:
                            base = x if u_bit else signed(x)
                        r = base >> -shift
                    out.append(self._sat(r, esize, not u_bit))
            return pack(out, esize)
        if opcode in (12, 13):                        # smax/umax/smin/umin
            for x, y in zip(av, bv):
                if u_bit:
                    r = max(x, y) if opcode == 12 else min(x, y)
                else:
                    r = (max(signed(x), signed(y)) if opcode == 12
                         else min(signed(x), signed(y)))
                out.append(r & emask)
            return pack(out, esize)
        if opcode in (14, 15):                        # sabd/uabd, saba/uaba
            for i, (x, y) in enumerate(zip(av, bv)):
                diff = abs(x - y) if u_bit else \
                    abs(signed(x) - signed(y))
                r = acc_vals[i] + diff if opcode == 15 else diff
                out.append(r & emask)
            return pack(out, esize)
        if opcode == 22:                              # sqdmulh/sqrdmulh
            if size == 3:
                raise UnsupportedInstruction(pc, w, "sqdmulh 2d")
            for x, y in zip(av, bv):
                prod = signed(x) * signed(y) * 2
                if u_bit:
                    prod += 1 << (esize - 1)
                out.append(self._sat(prod >> esize, esize, True))
            return pack(out, esize)
        if opcode in (20, 21, 23):                    # pairwise
            both = av + bv
            for i in range(len(av)):
                x, y = both[2 * i], both[2 * i + 1]
                if opcode == 23:                      # addp
                    if u_bit:
                        raise UnsupportedInstruction(pc, w, "addp U")
                    r = x + y
                elif opcode == 20:                    # smaxp/umaxp
                    r = max(x, y) if u_bit else \
                        max(signed(x), signed(y))
                else:                                 # sminp/uminp
                    r = min(x, y) if u_bit else \
                        min(signed(x), signed(y))
                out.append(r & emask)
            return pack(out, esize)
        raise UnsupportedInstruction(
            pc, w, f"NEON three-same opcode {opcode:05b} size {size}")

    def _neon_permute(self, pc, w, q_bit, size, opcode, rd, rn, rm):
        datasize = 128 if q_bit else 64
        esize = 8 << size
        if esize > datasize:
            raise UnsupportedInstruction(pc, w, "permute element size")
        count = datasize // esize
        emask = (1 << esize) - 1
        av = [(self.q[rn] >> (i * esize)) & emask for i in range(count)]
        bv = [(self.q[rm] >> (i * esize)) & emask for i in range(count)]
        half = count // 2
        if opcode == 0b011:                           # zip1
            out = [x for pair in zip(av[:half], bv[:half]) for x in pair]
        elif opcode == 0b111:                         # zip2
            out = [x for pair in zip(av[half:], bv[half:]) for x in pair]
        elif opcode == 0b001:                         # uzp1
            out = av[0::2] + bv[0::2]
        elif opcode == 0b101:                         # uzp2
            out = av[1::2] + bv[1::2]
        elif opcode == 0b010:                         # trn1
            out = []
            for i in range(0, count, 2):
                out += [av[i], bv[i]]
        elif opcode == 0b110:                         # trn2
            out = []
            for i in range(1, count, 2):
                out += [av[i], bv[i]]
        else:
            raise UnsupportedInstruction(pc, w, "permute opcode")
        result = 0
        for i, val in enumerate(out[:count]):
            result |= val << (i * esize)
        self.q[rd] = result & ((1 << datasize) - 1)
        return True

    def _neon_copy(self, pc, w, q_bit, u_bit, imm5, opcode, rd, rn):
        # size = lowest set bit of imm5<3:0>; index = imm5<4:size+1>
        low = imm5 & 0xF
        if low == 0:
            raise UnsupportedInstruction(pc, w, "copy imm5 reserved")
        size = (low & -low).bit_length() - 1
        esize = 8 << size
        index = imm5 >> (size + 1)
        emask = (1 << esize) - 1
        if opcode == 0b00000:                         # dup element
            if u_bit:
                # scalar dup (mov scalar): 0 1 0 11110 ... -- cls is
                # 01110 here only for vector; scalar form has cls
                # 11110 and never reaches _neon.  u=1 here is reserved.
                raise UnsupportedInstruction(pc, w, "dup element U=1")
            if size == 3 and not q_bit:
                raise UnsupportedInstruction(pc, w, "dup 1d")
            datasize = 128 if q_bit else 64
            elem = (self.q[rn] >> (index * esize)) & emask
            result = 0
            for i in range(datasize // esize):
                result |= elem << (i * esize)
            self.q[rd] = result
            return True
        if opcode == 0b00001:                         # dup general
            if u_bit:
                raise UnsupportedInstruction(pc, w, "dup general U=1")
            datasize = 128 if q_bit else 64
            elem = self.get_x(rn) & emask
            result = 0
            for i in range(datasize // esize):
                result |= elem << (i * esize)
            self.q[rd] = result
            return True
        if opcode == 0b00011 and not u_bit:           # ins (general)
            cur = self.q[rd]
            cur = (cur & ~(emask << (index * esize))) | \
                ((self.get_x(rn) & emask) << (index * esize))
            self.q[rd] = cur & MASK128
            return True
        if u_bit and (opcode >> 4) == 0:              # ins (element)
            imm4 = opcode & 0xF
            src_index = imm4 >> size
            elem = (self.q[rn] >> (src_index * esize)) & emask
            cur = self.q[rd]
            cur = (cur & ~(emask << (index * esize))) | \
                (elem << (index * esize))
            self.q[rd] = cur & MASK128
            return True
        if opcode in (0b00101, 0b00111):              # smov / umov
            elem = (self.q[rn] >> (index * esize)) & emask
            if opcode == 0b00101:                     # smov
                value = _sext(elem, esize)
            else:
                value = elem
            if q_bit:                                 # to x register
                self.set_x(rd, value & MASK64)
            else:
                self.set_w(rd, value & MASK32)
            return True
        raise UnsupportedInstruction(pc, w, f"NEON copy opcode {opcode:05b}")

    def _neon_ls(self, pc, w, cls):
        rd, rn, rm = w & 31, (w >> 5) & 31, (w >> 16) & 31
        q_bit = (w >> 30) & 1
        post = (w >> 23) & 1
        load = (w >> 22) & 1
        r_bit = (w >> 21) & 1
        base = self.get_x(rn, sp_ok=True)
        datasize = 128 if q_bit else 64
        nbytes = datasize // 8

        if cls == 0b01100:                            # multi-structure
            if r_bit:
                raise UnsupportedInstruction(pc, w, "ld/st structure R=1")
            opcode = (w >> 12) & 0xF
            size = (w >> 10) & 3
            # ld1/st1 multi (no interleave) vs ld2/3/4 interleave
            plain = {0b0111: 1, 0b1010: 2, 0b0110: 3, 0b0010: 4}
            inter = {0b1000: 2, 0b0100: 3, 0b0000: 4}
            if opcode in plain:
                count = plain[opcode]
                total = count * nbytes
                if load:
                    for i in range(count):
                        self.q[(rd + i) % 32] = self.mem.read_int(
                            base + i * nbytes, nbytes)
                else:
                    for i in range(count):
                        self.mem.write_int(base + i * nbytes,
                                           self.q[(rd + i) % 32], nbytes)
            elif opcode in inter:
                count = inter[opcode]
                esize = 8 << size
                lanes = datasize // esize
                total = count * nbytes
                if load:
                    regs = [[0] * lanes for _ in range(count)]
                    for j in range(count * lanes):
                        elem = self.mem.read_int(
                            base + j * (esize // 8), esize // 8)
                        regs[j % count][j // count] = elem
                    for i in range(count):
                        self.q[(rd + i) % 32] = self._pack_lanes(
                            regs[i], esize, datasize)
                else:
                    regs = [self._lanes(self.q[(rd + i) % 32],
                                         esize, datasize)
                            for i in range(count)]
                    for j in range(count * lanes):
                        self.mem.write_int(
                            base + j * (esize // 8),
                            regs[j % count][j // count], esize // 8)
            else:
                raise UnsupportedInstruction(
                    pc, w, f"ld/st structure opcode {opcode:04b}")
            if post:
                delta = total if rm == 31 else self.get_x(rm)
                self.set_x(rn, base + delta, sp_ok=True)
            return True

        # single-structure: opcode bits15-13, S bit12, size bits11-10,
        # R bit21.  opcode 6/7 = replicate (ld1r..ld4r), opcode
        # 0..5 = lane load/store of 1..4 registers (ld1..ld4 lane).
        opcode = (w >> 13) & 7
        s_bit = (w >> 12) & 1
        size = (w >> 10) & 3
        if opcode >= 6:
            if not load:
                raise UnsupportedInstruction(pc, w, "st replicate")
            count = (opcode - 6) * 2 + r_bit + 1
            esize = 8 << size
            for i in range(count):
                elem = self.mem.read_int(base + i * (esize // 8),
                                         esize // 8)
                result = 0
                for lane in range(datasize // esize):
                    result |= elem << (lane * esize)
                self.q[(rd + i) % 32] = result
            if post:
                delta = count * (esize // 8) if rm == 31 \
                    else self.get_x(rm)
                self.set_x(rn, base + delta, sp_ok=True)
            return True
        count = (opcode & 1) * 2 + r_bit + 1
        # lane index encoding depends on element size class:
        # opcode<2: B, opcode 2/3: H, opcode 4/5: S/D
        scale = opcode >> 1                           # 0=B 1=H 2=S/D
        if scale == 0:
            esize, index = 8, (q_bit << 3) | (s_bit << 2) | size
        elif scale == 1:
            if size & 1:
                raise UnsupportedInstruction(pc, w, "ld1 H size")
            esize, index = 16, (q_bit << 2) | (s_bit << 1) | (size >> 1)
        elif scale == 2:
            if size == 0:
                esize, index = 32, (q_bit << 1) | s_bit
            elif size == 1 and s_bit == 0:
                esize, index = 64, q_bit
            else:
                raise UnsupportedInstruction(pc, w, "ld1 S/D size")
        else:
            raise UnsupportedInstruction(pc, w, "ld1 scale")
        nbytes_elem = esize // 8
        emask = (1 << esize) - 1
        for i in range(count):
            reg = (rd + i) % 32
            addr = base + i * nbytes_elem
            if load:
                elem = self.mem.read_int(addr, nbytes_elem)
                cur = self.q[reg]
                cur = (cur & ~(emask << (index * esize))) | \
                    (elem << (index * esize))
                self.q[reg] = cur & MASK128
            else:
                elem = (self.q[reg] >> (index * esize)) & emask
                self.mem.write_int(addr, elem, nbytes_elem)
        if post:
            delta = count * nbytes_elem if rm == 31 else self.get_x(rm)
            self.set_x(rn, base + delta, sp_ok=True)
        return True


# ---------------------------------------------------------------- FP misc
def _fdiv(a, b):
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return float("nan")
        return math.copysign(float("inf"),
                             math.copysign(1.0, a) * math.copysign(1.0, b))
    return a / b


def _fmax(a, b):
    if math.isnan(a):
        return b
    if math.isnan(b):
        return a
    return max(a, b)


def _fmin(a, b):
    if math.isnan(a):
        return b
    if math.isnan(b):
        return a
    return min(a, b)


def _fp_imm8(imm8):
    """FPExpandImm: aBbbbbbc defgh -> sign/exp/mantissa (single view;
    value is exact in both s and d)."""
    sign = -1.0 if imm8 >> 7 else 1.0
    exp = ((imm8 >> 6) & 1) ^ 1          # NOT b
    exp_field = (exp << 2) | ((imm8 >> 4) & 3)
    mant = imm8 & 0xF
    # value = sign * (16+mant)/16 * 2^(exp_field-3)  [for the s form
    # with exponent bias folded; standard table: 0x70 -> 1.0]
    return sign * (16 + mant) / 16.0 * (2.0 ** (exp_field - 3))


def _frint(a, opcode, rmode):
    if math.isnan(a) or math.isinf(a):
        return a
    # opcode 8..15 / rmode select n/m/p/z/x/i variants; approximate
    # with the common four (exact for values representable in s/d).
    mode = {8: "n", 9: "m", 10: "p", 11: "z"}.get(opcode)
    if mode is None:
        mode = ("n", "m", "p", "z")[rmode]
    if mode == "n":
        return float(round(a))            # round-half-even
    if mode == "m":
        return float(math.floor(a))
    if mode == "p":
        return float(math.ceil(a))
    return float(math.trunc(a))


def _fcvt_to_int(a, rmode, unsigned, bits):
    if math.isnan(a):
        return 0
    if rmode == 0:                            # nearest, ties to even
        value = round(a)
    elif rmode == 1:                          # toward -inf
        value = math.floor(a) if math.isfinite(a) else a
    elif rmode == 2:                          # toward +inf
        value = math.ceil(a) if math.isfinite(a) else a
    else:                                     # toward zero
        value = math.trunc(a) if math.isfinite(a) else a
    if unsigned:
        lo, hi = 0, (1 << bits) - 1
    else:
        lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    if value == float("inf"):
        return hi
    if value == float("-inf"):
        return lo
    return max(lo, min(hi, int(value)))


def _bits_to_fp(bits_val, is_double):
    if is_double:
        return struct.unpack("<d", struct.pack("<Q", bits_val))[0]
    return struct.unpack("<f", struct.pack("<I", bits_val & MASK32))[0]


def _fp_to_bits(value, is_double):
    if is_double:
        return struct.unpack("<Q", struct.pack("<d", value))[0]
    return struct.unpack("<I", struct.pack("<f", value))[0]


def _expand_neon_imm(op, cmode, imm8):
    """AdvSIMDExpandImm -> 64-bit pattern, or None if reserved."""
    if cmode >> 3 == 0:                       # 0xxx: 32-bit shifted
        shift = ((cmode >> 1) & 3) * 8
        elem = (imm8 << shift) & MASK32
        return elem | (elem << 32)
    if cmode >> 2 == 0b10:                    # 10xx: 16-bit shifted
        shift = ((cmode >> 1) & 1) * 8
        elem = (imm8 << shift) & 0xFFFF
        return elem * 0x0001000100010001
    if cmode >> 1 == 0b110:                   # 110x: 32-bit MSL
        shift = 16 if cmode & 1 else 8
        elem = ((imm8 << shift) | ((1 << shift) - 1)) & MASK32
        return elem | (elem << 32)
    if cmode == 0b1110:
        if op == 0:                           # byte replicate
            return imm8 * 0x0101010101010101
        # 64-bit: each bit -> 0xFF / 0x00 byte
        result = 0
        for i in range(8):
            if (imm8 >> i) & 1:
                result |= 0xFF << (i * 8)
        return result
    if cmode == 0b1111 and op == 0:
        # FMOV vector immediate (single): imm8 -> f32 bits replicated
        bits32 = _fp_to_bits(_fp_imm8(imm8), False)
        return bits32 | (bits32 << 32)
    return None
