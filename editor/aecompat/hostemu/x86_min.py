"""x86-64 interpreter (original, pure stdlib) for running native .aex code.

Goal: execute real compiler output (MSVC/clang x86-64, Win64 ABI) far
enough to run an AE plugin's EffectMain, with WinAPI/CRT imports arriving
as host trampolines (register_host) rather than CPU instructions.

Coverage (see SUPPORTED for the enumerated list):
  * sparse paged memory: arbitrary VAs (image at 0x180000000, stack at
    0x7F...), map_region(addr, data, perms); unmapped or wrong-permission
    access raises MemoryError.
  * full ModRM/SIB addressing: disp8/32, RIP-relative, scaled index,
    FS/GS segment bases (fs_base/gs_base, default 0 so a TLS block can be
    mapped at a chosen VA and fs_base pointed at it).  0x67 truncates the
    effective address to 32 bits (implemented, not ignored).  Other
    segment overrides have base 0, as in long mode.
  * integer core: 8/16/32/64-bit operands, all REX bits, high-byte regs,
    mov/movzx/movsx/movsxd/lea/xchg, ALU incl. adc/sbb, mul/imul/div/idiv,
    shifts/rotates, cmovcc/setcc/jcc (all 16 conditions), loop/jrcxz,
    call/ret imm16/indirect jmp+call, push/pop imm, enter/leave,
    cbw/cwde/cdqe/cwd/cdq/cqo, bsr/bsf/tzcnt/lzcnt/popcnt, bt family,
    xadd/cmpxchg/cmpxchg8b/16b, crc32, string ops with rep/repe/repne,
    lahf/sahf/pushf/popf, cpuid/rdtsc/rdtscp stubs, endbr64 nop.
  * SSE/SSE2/SSE3/SSSE3/SSE4.1: 16 xmm registers (.xmm, 128-bit ints),
    packed/scalar FP arithmetic, conversions, shuffles, packed integer
    ops, pshufb, round/blend/extract/insert, comiss/ucomiss flags.
  * AVX VEX 2/3-byte: 128/256-bit forms (.ymm, 256-bit ints; .xmm is the
    low half), three-operand forms, vbroadcastss/sd/f128, vperm2f128,
    vinsertf128/vextractf128, vzeroupper/vzeroall.
  * FMA (VEX+EVEX, 132/213/231, packed+scalar, add/sub/addsub variants,
    single-rounding via exact Fraction arithmetic), BMI1/BMI2
    (andn/bextr/blsi/blsmsk/blsr/bzhi/pdep/pext/mulx/rorx/sarx/shlx/shrx),
    ADX (adcx/adox), AES-NI/VAES, PCLMULQDQ/VPCLMULQDQ, SHA-NI,
    AVX2 gathers (VSIB), F16C.
  * EVEX/AVX-512F/BW/DQ/VL major subset: zmm0-31 (.zmm, 512-bit ints;
    .ymm/.xmm are the low parts of zmm0-15), k0-7 mask registers with
    merging/zeroing masking, embedded broadcast {1to16}/{1to8}, FP and
    packed-integer arithmetic, compares to k, permutes (incl.
    vpermt2/vpermi2/vpermb/vpternlog), converts, valign, vblendm,
    vpmov*b2m/m2b, gathers, kmov/kand/kor/kxor/knot/kortest/ktest/
    kshift.  EVEX forms outside the subset raise UnsupportedOpcode.
  * AVX-512VBMI/VBMI2 (vpmultishiftqb, vpshufbitqmb, vpopcntb/w,
    vpshld/vpshrd imm+variable, compress/expand b/w), VNNI + VNNI-INT8
    dot products (EVEX and VEX forms, saturating variants), BF16
    (vdpbf16ps, vcvtneps2bf16, vcvtne2ps2bf16; EVEX and VEX), IFMA
    vpmadd52l/huq, CD vpconflictd/q, scatter (vpscatter*/vscatter*,
    masked, fault-suppressed), compress/expand ps/pd/d/q register and
    memory forms, saturating pmov down-converts.
  * GFNI (gf2p8mulb, gf2p8affineqb, gf2p8affineinvqb; legacy SSE,
    VEX 128/256 and EVEX 128/256/512 forms, writemask and the
    affine {1to8} qword broadcast).  The affine matrix is per
    64-bit lane: output bit (7-i) is the parity of matrix byte i
    ANDed with the input byte, XOR the imm8 constant; the INV form
    applies the GF(2^8) inverse (poly 0x11B) before the affine map.
  * AVX512-FP16 (EVEX.U=1): packed/scalar add/sub/mul/div/min/max/
    sqrt, FMA 132/213/231 (+addsub/subadd, fnmadd/fnmsub), compare
    to k (imm8 predicates), vcomish/vucomish, vmovsh/vmovw,
    converts ph<->psx/pd/dq/qq/w and unsigned variants, scalar
    sh<->ss/sd/si/usi, vrcpph/vrsqrtph (+scalar; exact-rounded
    results, inside the architectural error bound but not
    bit-identical to the hardware approximation, same policy as
    the existing vrcp14ps), vgetexpph/sh, vscalefph/sh,
    vrndscaleph/sh, vfpclassph/sh, complex multiply-add/multiply
    (vfmaddcph/vfcmaddcph/vfmulcph/vfcmulcph + scalar csh forms;
    32-bit pair masking/broadcast, rounding at each of the two
    FMA boundaries per the Intel pseudocode, dest==src register
    forms reported unsupported instead of #UD), vgetmantph/sh
    (imm8 interval + sign control, special values per Intel
    Table 5-20) and vreduceph/sh (exact src - ROUND(2^M*src)*2^-M
    with the imm8 rounding mode applied to both steps).
    Arithmetic is single-rounding exact (Fraction) to binary16,
    subnormals included; NaN inputs are quieted and propagated,
    invalid operations produce the QNaN 0x7E00.  Embedded
    broadcast {1to8/16/32} and embedded rounding
    {rn/rd/ru/rz-sae} are supported on the forms with rounding
    control (arith/sqrt/FMA/complex/scalef and the 512-bit-source
    or scalar converts; assembler-verified whitelist, directed
    forms elsewhere raise UnsupportedOpcode).
  * VP2INTERSECTD/Q (EVEX F2 0F38 68, 128/256/512, broadcast;
    even/odd k pair, aaa/z must be 0), SHA512 (VEX.256 F2 0F38
    CB/CC/CD vsha512rnds2/msg1/msg2, register-only), SM3
    (vsm3msg1/msg2 0F38 DA NP/66, vsm3rnds2 66 0F3A DE imm8)
    and SM4 (vsm4rnds4/vsm4key4 0F38 DA F2/F3; VEX 128/256 and
    the AVX10 EVEX 128/256/512 forms, no writemask/broadcast).
    CPUID advertises VP2INTERSECT (7.0 EDX.8) and SHA512/SM3/
    SM4 (7.1 EAX.0/1/2).
  * CET shadow stack / IBT core (opt-in, unadvertised -- see
    NOT supported): IA32_U_CET (0x6A0) SH_STK_EN/WR_SHSTK_EN/
    ENDBR_EN, IA32_S_CET (0x6A2), IA32_PL0..3_SSP (0x6A4-7)
    MSR models; call pushes the return address on the shadow
    stack (guest memory at .ssp), ret verifies it (#CP Trap on
    mismatch), indirect call/jmp verify an ENDBR64/32 landing
    pad under ENDBR_EN; RDSSPD/Q, INCSSPD/Q, WRSSD/Q, WRUSSD/Q,
    RSTORSSP/SAVEPREVSSP restore-token switching, SETSSBSY/
    CLRSSBSY supervisor-token busy bit.  No CET XSAVE
    components, no shadow-stack page type, no far/sysexit
    transitions.
  * AVX10.2 VMINMAXPS/PD/PH + VMINMAXSS/SD/SH (EVEX 0F3A
    52/53, writemask/broadcast/{sae}, imm8[7:5] reserved):
    executed, AVX10 itself unadvertised (see below).
  * x87 minimum-plus: fld/fst/fstp/fild/fist/fistp (16/32/64/80-bit),
    fadd/fsub/fmul/fdiv (+reverse/pop forms), fxch, fcomi/fucomi(+p),
    fldz/fld1/fldpi..., fsqrt/fabs/fchs/frndint, trig stubs via math.
    Stack is .st, a list whose [0] is ST(0) (top).
  * host trampolines: register_host(addr, fn); when RIP reaches addr,
    fn(cpu) runs, then the return address is popped from the stack and
    execution continues.  Win64 helpers: arg(i) (rcx/rdx/r8/r9, then
    stack at [rsp+0x28] for the 5th -- return address + shadow space),
    farg(i)/arg_f32(i) from xmm0-3, set_return(v) -> rax,
    set_return_f64/f32 -> xmm0.  If fn returns an int it becomes rax.

  * XSAVE/XSAVEOPT/XSAVEC/XSAVES + XRSTOR/XRSTORS (standard and
    compacted formats, components x87/SSE/AVX/opmask/ZMM_Hi256/
    Hi16_ZMM/XTILECFG/XTILEDATA; supervisor components are empty,
    IA32_XSS = 0; XCR0 = 0x600E7, full standard area 10688 bytes
    with XTILECFG 64B @2432 and XTILEDATA 8192B @2496 -- no
    PKRU/CET/HDC components exist here, so the tile offsets are
    lower than Sapphire Rapids', and CPUID leaf D reports these),
    MOVNTI/MOVDIRI/MOVDIR64B/ENQCMD(S) stores, RDPID.
  * AMX-TILE/AMX-INT8/AMX-BF16 (palette 1: tmm0-7, 16 rows x 64B):
    LDTILECFG/STTILECFG/TILERELEASE/TILEZERO, TILELOADD/
    TILELOADDT1/TILESTORED (SIB base+disp = row 0, scaled index =
    stride, restartable via TILECFG.start_row on a row fault),
    TDPBSSD/TDPBSUD/TDPBUSD/TDPBUUD and TDPBF16PS (two FP32
    partial sums, DAZ/FTZ, RNE per FMA step, MXCSR untouched).
    Invalid palette/shape/reserved config -> Trap("gp"), bad
    shape/distinctness/unconfigured tile -> Trap("ud"), and
    IA32_XFD[18] (modelled in .xfd, CPUID leaf D.1 EAX.4) blocks
    tile-data instructions with Trap("nm") + .xfd_err, except
    LDTILECFG/TILERELEASE/STTILECFG which never raise #NM.
    CPUID advertises AMX-BF16/TILE/INT8 (7.0 EDX.22/24/25) and
    the tile/TMUL leaves 1DH/1EH.
  * AVX512DQ range/reduce/fixupimm/fpclass/getmant (packed and
    scalar ps/pd/ss/sd, imm8 controls honoured), vrcp14/vrsqrt14
    ps/pd/ss/sd (exact-rounded results, inside the architectural
    2^-14 error bound but not bit-identical to the hardware
    approximation, same policy as the FP16 rcp/rsqrt).

NOT supported (raise UnsupportedOpcode with byte+RIP, or Trap):
  AMX-FP16 (7.1 EAX.21, TDPFP16PS), AMX-COMPLEX (7.1 EDX.8),
  AMX-FP8/TRANSPOSE/TF32/AVX512/MOVRS (leaf 1EH.1 discrete
  flags) and ACE palette 2: none implemented, none advertised;
  only the Sapphire Rapids AMX-TILE/INT8/BF16 set above runs.
  AVX10 as an advertised feature: CPUID 7.1 EDX.19 and leaf 24H
  (version in 24.0 EBX, discrete flags in 24.1) stay clear/zero
  because the converged-ISA contract is wider than the
  implemented subset -- AVX10.1 requires the full AVX-512 set at
  128/256/512 without VL gating plus its own additions, and
  AVX10.2 adds BF16 arithmetic, FP8/saturating conversions,
  VCOMX, EVEX VNNI-INT16 and more (96 mnemonics) -- so
  advertising it would send guests into UnsupportedOpcode even
  though AVX10-gated forms execute: the SM4 EVEX forms and, as
  of slice C, the AVX10.2 VMINMAXPS/PD/PH/SS/SD/SH family
  (EVEX 0F3A 52/53, IEEE 754-2019 minimum/maximum imm8).
  CET as an advertised feature: CET-SS (7.0 ECX.7) / CET-IBT
  (7.0 EDX.20) stay clear even though slice C implements the
  enforcement core (below), because advertising them promises
  an OS contract this host does not provide: CET_U/CET_S XSAVE
  components 11/12, shadow-stack page type, arch_prctl /
  signal-frame SSP handling and supervisor transitions.  A
  guest that trusted the bits would enable CET through paths
  that do not exist here.  Enforcement itself is opt-in via
  IA32_U_CET/IA32_S_CET (host-set .cet_u/.ssp or guest WRMSR,
  which is not privilege-checked here, same policy as
  IA32_XFD); with the enable bits clear every CET instruction
  keeps its CET-less behaviour (endbr/incssp/rstorssp nop,
  rdssp register unchanged).
  RTM/HLE (xbegin/xabort),
  EVEX converts outside the implemented subset, far
  call/jmp/ret, IN/OUT, privileged ops, MMX register file as such
  (MMX encodings execute on the low 64 bits of the xmm register),
  precise x87 80-bit intermediate precision (values held as double),
  MXCSR rounding/denormal modes (round-to-nearest only), exceptions/SEH
  (those are host/loader concerns; int3/ud2/divide-error raise Trap).
"""
from __future__ import annotations

import math
import struct
import time

REGS = ["rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi",
        "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15"]
MASK64 = 0xFFFFFFFFFFFFFFFF
_PAGE = 0x1000
_ALU = ("add", "or", "adc", "sbb", "and", "sub", "xor", "cmp")

SUPPORTED = (
    # memory / addressing
    "sparse paged memory + map_region(perms)", "SIB/disp8/disp32/RIP-rel",
    "FS/GS segment base (fs_base/gs_base)", "0x66 operand size",
    "0x67 address size (32-bit truncation)", "REX.W/R/X/B",
    "8/16/32/64-bit operands + high-byte regs",
    # integer
    "mov r/m,r / r,r/m / imm (8/16/32/64, moffs, mov imm->mem)",
    "movzx/movsx/movsxd", "lea", "xchg (incl. 91-97)",
    "add/or/adc/sbb/and/sub/xor/cmp/test (reg/mem/imm/acc forms)",
    "inc/dec/neg/not", "mul/imul (1/2/3-operand)", "div/idiv",
    "shl/shr/sar/rol/ror/rcl/rcr (imm8/1/CL)",
    "cmovcc (16 cond)", "setcc (16 cond)",
    "jcc rel8/rel32 (16 cond)", "loop/loope/loopne/jrcxz",
    "call rel32/indirect", "jmp rel8/rel32/indirect", "ret/ret imm16",
    "push/pop reg/mem/imm8/imm32", "enter/leave",
    "cbw/cwde/cdqe", "cwd/cdq/cqo",
    "bsf/bsr/tzcnt/lzcnt/popcnt", "bt/bts/btr/btc (reg+imm8)",
    "xadd/cmpxchg/cmpxchg8b/16b", "bswap", "crc32 (CRC32C)",
    "movs/stos/lods/cmps/scas (8/16/32/64) + rep/repe/repne",
    "cld/std/clc/stc/cmc", "lahf/sahf/pushf/popf",
    "nop + multi-byte nop (0F 1F) + endbr64/32", "pause",
    "CET (opt-in via IA32_U_CET/S_CET, unadvertised): shadow-"
    "stack call/ret check, IBT endbr check, rdssp/incssp/"
    "wrss/wruss/rstorssp/saveprevssp/setssbsy/clrssbsy",
    "AVX10.2 vminmaxps/pd/ph/ss/sd/sh (EVEX 0F3A 52/53; "
    "AVX10 unadvertised)",
    "cpuid (advertised bits = implemented subset; see _cpuid)", "rdtsc/rdtscp stub", "rdrand/rdseed stub",
    "prefetch/clflush/fences (nop)", "ldmxcsr/stmxcsr",
    "fxsave/fxrstor (xmm area)", "xgetbv (XCR0 / XCR0|XSS)",
    "xsave/xsaveopt/xsavec/xsaves + xrstor/xrstors "
    "(standard+compacted, 10688B full area, XFD modelled)",
    "AMX-TILE ldtilecfg/sttilecfg/tilerelease/tilezero "
    "tileloadd/tileloadt1/tilestored (palette 1, tmm0-7)",
    "AMX-INT8 tdpbssd/tdpbsud/tdpbusd/tdpbuud",
    "AMX-BF16 tdpbf16ps (DAZ/FTZ RNE partial sums)",
    "movnti/movdiri/movdir64b/enqcmd/enqcmds stores", "rdpid",
    "int3/ud2/int/hlt/div0 -> Trap",
    # SSE
    "xmm0-15 (.xmm 128-bit)",
    "movaps/movups/movapd/movupd/movdqa/movdqu/movq/movd",
    "movss/movsd (merge + load-zero forms)", "movlps/movhps/movlpd/movhpd",
    "movhlps/movlhps", "movsldup/movshdup/movddup/lddqu",
    "movntps/movntpd/movntdq/movntsd/ss", "maskmovdqu",
    "add/sub/mul/div/min/max/sqrt ps/pd/ss/sd",
    "rsqrtps/ss rcpps/ss", "and/andn/or/xor ps/pd",
    "cmpps/cmppd/cmpss/cmpsd imm8", "comiss/comisd/ucomiss/ucomisd",
    "shufps/shufpd", "unpckl/h ps/pd", "movmskps/pd",
    "cvtsi2ss/sd cvttss2si/cvttsd2si cvtss2si/cvtsd2si",
    "cvtss2sd/cvtsd2ss cvtps2pd/cvtpd2ps cvtdq2ps/cvtps2dq/cvttps2dq",
    "cvtpd2dq/cvttpd2dq",
    "pxor/pand/pandn/por", "padd/padd s/us/paddq", "psub/psub s/us/psubq",
    "pmullw/pmulhw/pmulhuw/pmulld/pmuludq/pmaddwd/pmaddubsw",
    "pcmpeq b/w/d/q pcmpgt b/w/d/q", "pmin/pmax s/us b/w/d",
    "packsswb/packssdw/packuswb/packusdw",
    "punpckl/h bw/wd/dq/qdq", "psll/psrl/psra w/d/q (imm+xmm) pslldq/psrldq",
    "pshufd/pshufhw/pshuflw/pshufb", "pavgb/pavgw/psadbw",
    "phadd/phsub (+sw) psign b/w/d pmulhrsw pabs b/w/d",
    "pmovsx*/pmovzx* (SSE4.1)", "pmovmskb", "ptest",
    "hadd/hsub ps/pd addsubps/pd",
    "roundss/sd/ps/pd (SSE4.1)", "blendps/pd pblendw blendvps/pd pblendvb",
    "extractps/insertps pinsrb/d/q pextrb/d/q/w",
    "dpps/dppd palignr phminposuw",
    "pcmpestri/m pcmpistri/m (basic modes)",
    # AVX
    "ymm0-15 (.ymm 256-bit, .xmm = low half)",
    "VEX 2/3-byte decode (128/256-bit)",
    "vmovaps/vmovups/vmovss/vmovsd/vmovdqa/vmovdqu",
    "vadd/vsub/vmul/vdiv/vmin/vmax/vsqrt ps/pd/ss/sd (128/256)",
    "vxorps/pd vandps/pd vorps/pd vandnps/pd",
    "vshufps/vshufpd vunpckl/h vcmpps/pd/ss/sd",
    "vbroadcastss/sd/f128", "vperm2f128 vinsertf128 vextractf128",
    "vpermilps (imm+reg)", "vzeroupper/vzeroall",
    "vpermps/vpermd/vpermq/vpermpd vpblendd",
    "vinserti128/vextracti128/vperm2i128",
    "vmaskmovps/pd vpmaskmovd/q vpbroadcastb/w/d/q",
    "packed-integer VEX forms (vpadd/vpsub/vpxor/vpand/vpor/vpshufb...)",
    "vmovmskps/pd vcomiss/vucomiss vround* vblend* vextractps/vinsertps",
    "FMA 132/213/231 ps/pd/ss/sd (add/sub/fnmadd/fnmsub/addsub/subadd)",
    "BMI1/BMI2 andn/bextr/blsi/blsmsk/blsr/bzhi/pdep/pext/mulx/rorx",
    "sarx/shlx/shrx adcx/adox",
    "AES-NI aesenc/aesenclast/aesdec/aesdeclast/aesimc/aeskeygenassist",
    "VAES 256-bit aesenc/aesdec (+last)", "pclmulqdq/vpclmulqdq",
    "SHA-NI sha1rnds4/nexte/msg1/msg2 sha256rnds2/msg1/msg2",
    "SHA512 vsha512rnds2/vsha512msg1/vsha512msg2 (VEX.256 F2 0F38)",
    "SM3 vsm3msg1/vsm3msg2/vsm3rnds2 imm8 (VEX.128)",
    "SM4 vsm4rnds4/vsm4key4 (VEX 128/256 + EVEX 128/256/512)",
    "AVX2 gather vgatherdps/dpd/qps/qpd vpgatherdd/dq/qd/qq (VSIB+mask)",
    # EVEX / AVX-512
    "zmm0-31 (.zmm 512-bit) + k0-7 mask regs, merging/zeroing masking",
    "EVEX decode (R/X/B/R'/V' extension, LL 128/256/512, pp, W, aaa)",
    "EVEX vmovaps/ups/dqa32/dqa64/dqu8/16/32/64 + masked moves",
    "EVEX vadd/vsub/vmul/vdiv/vmin/vmax/vsqrt ps/pd/ss/sd",
    "EVEX vand/vandn/vor/vxor ps/pd vpandd/q vpadd/sub/mul b/w/d/q",
    "EVEX vcmpps/pd/ss/sd -> k, vpcmpd/q/ud/uq imm -> k, vpcmpeq/gt -> k",
    "EVEX vbroadcastss/sd vpbroadcastb/w/d/q + embedded {1to16}/{1to8}",
    "EVEX vpermps/d/q/pd vpermt2ps/pd/d/q vpermi2ps/pd/d/q vpermb/w",
    "EVEX valignd/q vshufps/pd vunpckl/h vpternlogd/q vblendmps/pd/d/q",
    "EVEX vcvtps2pd/pd2ps/dq2ps/ps2dq/tps2dq vcvtsi2ss/sd cvttss2si",
    "EVEX vcvt(t)ps/pd2udq vcvtudq2ps/pd vcvt(t)ps/pd2(u)qq "
    "vcvt(u)qq2ps/pd (exact, ER/SAE, mask, broadcast)",
    "EVEX vextractf32x4/i32x4/f64x2/i64x2 vinsertf32x4/i32x4/...",
    "EVEX vpshufb/vpmulld/vpmin/max/vpabs/vpsllv/srlv/srav/vpsllw..q imm",
    "EVEX vpmovb2m/w2m/d2m/q2m vpmovm2b/w/d/q vpopcntd/q vplzcntd/q",
    "EVEX gather vpgatherdd/dq/qd/qq vgatherdps/dpd/qps/qpd",
    "EVEX scatter vpscatterdd/dq/qd/qq vscatterdps/dpd/qps/qpd (masked)",
    "EVEX FMA 132/213/231 (masked, broadcast)",
    "VBMI vpmultishiftqb vpshufbitqmb (+vpermb/vpermi2b/vpermt2b)",
    "VBMI2 vpopcntb/w vpshld/vpshrd w/d/q imm + vpshldv/vpshrdv",
    "compress/expand b/w/d/q + ps/pd (register + memory, masked)",
    "VNNI vpdpbusd/s vpdpwssd/s (EVEX+VEX, broadcast)",
    "VNNI-INT8 vpdpbssd/s vpdpbsud/s vpdpbuud/s (EVEX+VEX)",
    "BF16 vdpbf16ps vcvtneps2bf16 vcvtne2ps2bf16 (EVEX+VEX)",
    "IFMA vpmadd52luq vpmadd52huq",
    "CD vpconflictd vpconflictq",
    "VP2INTERSECT vp2intersectd/q (128/256/512, broadcast, k pair)",
    "pmov down-convert trunc/signed-sat/unsigned-sat (wb..qd)",
    "GFNI gf2p8mulb/affineqb/affineinvqb (legacy+VEX+EVEX, bcast)",
    "AVX512-FP16 vadd/vsub/vmul/vdiv/vmin/vmax/vsqrt ph+sh",
    "AVX512-FP16 FMA 132/213/231 ph+sh, vcmpph/sh -> k, vcomish",
    "AVX512-FP16 vmovsh/vmovw, converts ph<->psx/pd/dq/qq/w (+u)",
    "AVX512-FP16 vcvtsh<->ss/sd/si/usi, vrcp/vrsqrt/getexp/scalef",
    "AVX512-FP16 vrndscaleph/sh vfpclassph/sh",
    "AVX512-FP16 complex vfmaddcph/vfcmaddcph/vfmulcph/vfcmulcph+csh",
    "AVX512-FP16 vgetmantph/sh vreduceph/sh (imm8 controls)",
    "EVEX vrange/vreduce/vfixupimm/vfpclass/vgetmant ps/pd/ss/sd",
    "EVEX vrcp14/vrsqrt14 ps/pd/ss/sd (exact-rounded)",
    "EVEX vgetexp/vscalef scalar ss/sd, vcvtusi2ss/sd, "
    "vcvt(t)ss/sd2usi",
    "EVEX vmovsldup/vmovshdup/vmovddup, vprol/vpror imm+variable",
    "EVEX vptestmb/w + vptestnmb/w, vpmaddubsw/vpmulhrsw",
    "EVEX vpbroadcastb/w/d/q from GPR, vbroadcastf/i32x8/f64x4/i64x4",
    "EVEX vinsert/vextract f/i32x8/f64x4/i64x4",
    "kmovb/w/d/q kand/kandn/kor/kxor/kxnor/kadd/knot (b/w/d/q)",
    "kortest/ktest kshiftl/kshiftr (b/w/d/q)",
    # x87
    "x87 stack (.st list, [0]=top)",
    "fld/fst/fstp m32/m64/m80 fld st(i) fxch",
    "fild/fist/fistp/fisttp m16/m32/m64",
    "fadd/fsub/fsubr/fmul/fdiv/fdivr (mem/stack/pop forms)",
    "fiadd/fisub/fimul/fidiv (+reverse)", "fcom/fcomp/fcompp fucom/fucomp",
    "fcomi/fucomi/fcomip/fucomip (flags)",
    "fldz/fld1/fldpi/fldl2e/... fchs/fabs/fsqrt/frndint",
    "fsin/fcos/fsincos/fptan/fpatan/fyl2x/f2xm1 (math module)",
    "fldcw/fstcw/fnstsw fninit/fnclex",
    # host
    "register_host trampoline + Win64 arg()/farg()/set_return()",
)


class UnsupportedOpcode(Exception):
    def __init__(self, byte, rip, detail=""):
        super().__init__(
            f"unsupported opcode 0x{byte:02x} at rip=0x{rip:x}"
            + (f" ({detail})" if detail else ""))
        self.byte, self.rip, self.detail = byte, rip, detail


class Trap(Exception):
    """int3 / ud2 / divide error / hlt / int imm."""
    def __init__(self, kind, rip):
        super().__init__(f"trap {kind} at rip=0x{rip:x}")
        self.kind, self.rip = kind, rip


class Halted(Exception):
    pass


class GuestMemoryError(MemoryError):
    """Unmapped / wrong-permission guest access; carries the fault VA
    and access kind so the PE runtime can raise a guest access
    violation (0xC0000005) through SEH dispatch."""
    def __init__(self, va, perm, detail=""):
        super().__init__(f"VA 0x{va:x} {detail or 'not mapped'}")
        self.va, self.perm = va, perm


def _sext(v, bits):
    return v - (1 << bits) if v >> (bits - 1) else v


class _XmmView(list):
    """Live view: cpu.xmm[i] is the low 128 bits of cpu._ymm[i]."""
    def __init__(self, cpu):
        super().__init__([v & ((1 << 128) - 1) for v in cpu._ymm])
        self._cpu = cpu

    def __getitem__(self, i):
        if isinstance(i, slice):
            return [v & ((1 << 128) - 1) for v in self._cpu._ymm[i]]
        return self._cpu._ymm[i] & ((1 << 128) - 1)

    def __setitem__(self, i, v):
        if isinstance(i, slice):
            for j, val in zip(range(*i.indices(16)), v):
                self._cpu._ymm[j] = val & ((1 << 128) - 1)
        else:
            self._cpu._ymm[i] = v & ((1 << 128) - 1)

    def __iter__(self):
        return iter([v & ((1 << 128) - 1) for v in self._cpu._ymm])

    def __repr__(self):
        return repr([v & ((1 << 128) - 1) for v in self._cpu._ymm])


class _YmmView(list):
    """Live view of the full 256-bit registers."""
    def __init__(self, cpu):
        super().__init__(cpu._ymm)
        self._cpu = cpu

    def __getitem__(self, i):
        return self._cpu._ymm[i]

    def __setitem__(self, i, v):
        if isinstance(i, slice):
            for j, val in zip(range(*i.indices(16)), v):
                self._cpu._ymm[j] = val & ((1 << 256) - 1)
        else:
            self._cpu._ymm[i] = v & ((1 << 256) - 1)

    def __iter__(self):
        return iter(list(self._cpu._ymm))

    def __repr__(self):
        return repr(list(self._cpu._ymm))


class _ZmmView(list):
    """Live view of the 32 512-bit registers (low 256 of zmm0-15 are
    kept in sync with cpu._ymm around every EVEX instruction)."""
    def __init__(self, cpu):
        super().__init__(cpu._zmm)
        self._cpu = cpu

    def __getitem__(self, i):
        if isinstance(i, slice):
            self._cpu._sync_zmm_in()
            return list(self._cpu._zmm[i])
        if i < 16:
            self._cpu._sync_zmm_in()
        return self._cpu._zmm[i]

    def __setitem__(self, i, v):
        if isinstance(i, slice):
            for j, val in zip(range(*i.indices(32)), v):
                self._cpu._zmm[j] = val & ((1 << 512) - 1)
        else:
            self._cpu._zmm[i] = v & ((1 << 512) - 1)
        self._cpu._sync_zmm_out()

    def __iter__(self):
        self._cpu._sync_zmm_in()
        return iter(list(self._cpu._zmm))

    def __repr__(self):
        self._cpu._sync_zmm_in()
        return repr(list(self._cpu._zmm))


class X86Min:
    def __init__(self, mem_size=1 << 20, load_addr=0x10000):
        self._pages = {}          # page_base -> [bytearray|None, perms str]
        self.load_addr = load_addr
        self.mem_size = mem_size
        self.map_region(load_addr, mem_size, "rwx")
        self.reg = {r: 0 for r in REGS}
        rsp = (load_addr + mem_size - 0x1000) & MASK64
        if not self.is_mapped(rsp):
            self.map_region(rsp & ~(_PAGE - 1), 0x2000, "rw")
        self.reg["rsp"] = rsp
        self.rip = load_addr
        self.zf = self.sf = self.cf = self.of = False
        self.pf = self.af = self.df = False
        self._ymm = [0] * 16
        self._zmm = [0] * 32      # AVX-512; low 256 of 0-15 sync _ymm
        self.k = [0] * 8          # AVX-512 mask registers (64-bit)
        # AMX tile state (palette 1): TILECFG + tmm0-7, each tile
        # 16 rows of 64 bytes.  Palette 0 is the INIT state.
        self.tile_palette = 0
        self.tile_start_row = 0
        self.tile_rows = [0] * 8
        self.tile_colsb = [0] * 8
        self.tmm = [bytearray(1024) for _ in range(8)]
        # IA32_XFD / IA32_XFD_ERR model: only bits 17/18 exist
        # here.  The host (acting as OS) may set .xfd to keep tile
        # data from the guest; default 0 = AMX fully enabled, in
        # step with XCR0 bits 17/18 being set in xgetbv.
        self.xfd = 0
        self.xfd_err = 0
        # CET state (slice C): IA32_U_CET / IA32_S_CET MSR models,
        # the shadow-stack pointer and IA32_PL0..3_SSP.  All zero
        # (disabled) by default, matching a guest whose OS never
        # enabled CET: endbr64/incsspq then execute as the nops
        # they are on CET-less hardware and rdsspq reads 0.  The
        # host (acting as OS) may set .ssp/.cet_u directly, or the
        # guest may write the MSRs (WRMSR is not privilege-checked
        # here, same policy as IA32_XFD above); enforcement (call
        # pushes / ret checks / IBT) starts only when the enable
        # bits are set, so ordinary guests are unaffected.
        self.cet_u = 0
        self.cet_s = 0
        self.ssp = 0
        self.pl_ssp = [0, 0, 0, 0]
        self.st = []              # x87 stack, st[0] is top
        self.fpu_cw = 0x037F
        self.fpu_sw = 0
        self.mxcsr = 0x1F80
        self.fs_base = 0
        self.gs_base = 0
        self._hosts = {}
        self.executed = 0
        self.opcode_hist = {}
        self._fc_page = -1        # fetch cache: page base / its bytearray
        self._fc_data = None
        self._tsc = 0

    # -- register views -------------------------------------------------
    @property
    def xmm(self):
        return _XmmView(self)

    @xmm.setter
    def xmm(self, vals):
        for i, v in enumerate(vals):
            self._ymm[i] = v & ((1 << 128) - 1)

    @property
    def ymm(self):
        return _YmmView(self)

    @ymm.setter
    def ymm(self, vals):
        for i, v in enumerate(vals):
            self._ymm[i] = v & ((1 << 256) - 1)

    @property
    def zmm(self):
        return _ZmmView(self)

    @zmm.setter
    def zmm(self, vals):
        for i, v in enumerate(vals):
            self._zmm[i] = v & ((1 << 512) - 1)
        self._sync_zmm_out()

    def _sync_zmm_in(self):
        mask = (1 << 256) - 1
        for i in range(16):
            self._zmm[i] = (self._zmm[i] & ~mask) | (self._ymm[i] & mask)

    def _sync_zmm_out(self):
        mask = (1 << 256) - 1
        for i in range(16):
            self._ymm[i] = self._zmm[i] & mask

    @property
    def mem(self):
        """Snapshot of the default region (legacy convenience; the real
        store is the sparse page map -- use read()/write())."""
        return bytearray(self.read(self.load_addr, self.mem_size))

    # ---- sparse memory ------------------------------------------------
    def map_region(self, addr, data=None, perms="rwx"):
        """Map pages covering [addr, addr+len).  data: bytes to fill, an
        int size (zero-filled, lazily allocated), or None (one page)."""
        if data is None:
            size, blob = _PAGE, None
        elif isinstance(data, int):
            size, blob = data, None
        else:
            blob = bytes(data)
            size = len(blob)
        if size <= 0:
            size = _PAGE
        perms = perms or ""
        first = addr & ~(_PAGE - 1)
        last = (addr + size - 1) & ~(_PAGE - 1)
        pg = first
        while pg <= last:
            ent = self._pages.get(pg)
            if ent is None:
                self._pages[pg] = [None, perms]
            else:
                ent[1] = perms
            pg += _PAGE
        if blob:
            self._write_raw(addr, blob)
        return addr

    def unmap_region(self, addr, size):
        pg = addr & ~(_PAGE - 1)
        last = (addr + size - 1) & ~(_PAGE - 1)
        while pg <= last:
            self._pages.pop(pg, None)
            if pg == self._fc_page:
                self._fc_page, self._fc_data = -1, None
            pg += _PAGE

    def is_mapped(self, addr, size=1):
        pg = addr & ~(_PAGE - 1)
        last = (addr + max(size, 1) - 1) & ~(_PAGE - 1)
        while pg <= last:
            if pg not in self._pages:
                return False
            pg += _PAGE
        return True

    def _page(self, va, perm):
        ent = self._pages.get(va & ~(_PAGE - 1))
        if ent is None:
            raise GuestMemoryError(va, perm, "not mapped")
        if perm and perm not in ent[1]:
            raise GuestMemoryError(
                va, perm, f"lacks '{perm}' permission (perms={ent[1]!r})")
        return ent

    def _read_raw(self, va, size, perm):
        if size == 0:
            return b""
        off = va & (_PAGE - 1)
        if off + size <= _PAGE:
            ent = self._page(va, perm)
            if ent[0] is None:
                return bytes(size)
            return bytes(ent[0][off:off + size])
        out = bytearray()
        while size:
            n = min(size, _PAGE - (va & (_PAGE - 1)))
            out += self._read_raw(va, n, perm)
            va += n
            size -= n
        return bytes(out)

    def _write_raw(self, va, data):
        size = len(data)
        off = va & (_PAGE - 1)
        if off + size <= _PAGE:
            ent = self._page(va, None)
            if ent[0] is None:
                ent[0] = bytearray(_PAGE)
                if (va & ~(_PAGE - 1)) == self._fc_page:
                    self._fc_page, self._fc_data = -1, None
            ent[0][off:off + size] = data
            return
        pos = 0
        while pos < size:
            n = min(size - pos, _PAGE - (va & (_PAGE - 1)))
            self._write_raw(va, data[pos:pos + n])
            va += n
            pos += n

    def load(self, code: bytes, addr=None):
        """Load code (mapping the region rwx if needed), set RIP."""
        addr = self.load_addr if addr is None else addr
        if not self.is_mapped(addr, len(code)):
            self.map_region(addr, len(code), "rwx")
        self._write_raw(addr, bytes(code))
        self.rip = addr
        return addr

    def read(self, va, size):
        return self._read_raw(va, size, "r")

    def write(self, va, data):
        data = bytes(data)
        # permission check across the whole span first
        pg = va & ~(_PAGE - 1)
        last = (va + max(len(data), 1) - 1) & ~(_PAGE - 1)
        while pg <= last:
            self._page(pg, "w")
            pg += _PAGE
        self._write_raw(va, data)

    def _read_int(self, va, size):
        off = va & (_PAGE - 1)
        if off + size <= _PAGE:
            ent = self._page(va, "r")
            if ent[0] is None:
                return 0
            return int.from_bytes(ent[0][off:off + size], "little")
        return int.from_bytes(self._read_raw(va, size, "r"), "little")

    def _write_int(self, va, val, size):
        off = va & (_PAGE - 1)
        if off + size <= _PAGE:
            ent = self._page(va, "w")
            if ent[0] is None:
                ent[0] = bytearray(_PAGE)
                if (va & ~(_PAGE - 1)) == self._fc_page:
                    self._fc_page, self._fc_data = -1, None
            ent[0][off:off + size] = \
                (val & ((1 << (size * 8)) - 1)).to_bytes(size, "little")
            return
        self.write(va, (val & ((1 << (size * 8)) - 1)).to_bytes(size, "little"))

    # ---- fetch ---------------------------------------------------------
    def _fetch1(self):
        rip = self.rip
        if (rip & ~(_PAGE - 1)) == self._fc_page and self._fc_data is not None:
            self.rip = rip + 1
            return self._fc_data[rip & (_PAGE - 1)]
        ent = self._page(rip, "x")
        if ent[0] is None:
            ent[0] = bytearray(_PAGE)
        self._fc_page = rip & ~(_PAGE - 1)
        self._fc_data = ent[0]
        self.rip = rip + 1
        return ent[0][rip & (_PAGE - 1)]

    def _fetch(self, n):
        rip = self.rip
        if (rip & ~(_PAGE - 1)) == self._fc_page and self._fc_data is not None \
                and (rip & (_PAGE - 1)) + n <= _PAGE:
            self.rip = rip + n
            return bytes(self._fc_data[rip & (_PAGE - 1):
                                        (rip & (_PAGE - 1)) + n])
        data = self._read_raw(rip, n, "x")
        self.rip = rip + n
        return data

    def _fetch_int(self, n, signed=False):
        return int.from_bytes(self._fetch(n), "little", signed=signed)

    # ---- GPR helpers ---------------------------------------------------
    def _get_reg(self, idx, size, rex=False):
        """size in bytes; rex=True disables high-byte regs (ah..bh)."""
        if size == 8:
            return self.reg[REGS[idx]]
        v = self.reg[REGS[idx - 4]] if (size == 1 and not rex
                                        and 4 <= idx <= 7) else self.reg[REGS[idx]]
        if size == 1:
            return (v >> 8) & 0xFF if (not rex and 4 <= idx <= 7) else v & 0xFF
        return v & ((1 << (size * 8)) - 1)

    def _set_reg(self, idx, val, size, rex=False):
        if size == 8:
            self.reg[REGS[idx]] = val & MASK64
        elif size == 4:
            self.reg[REGS[idx]] = val & 0xFFFFFFFF
        elif size == 2:
            self.reg[REGS[idx]] = (self.reg[REGS[idx]] & ~0xFFFF) | (val & 0xFFFF)
        elif not rex and 4 <= idx <= 7:      # ah/ch/dh/bh
            name = REGS[idx - 4]
            self.reg[name] = (self.reg[name] & ~0xFF00) | ((val & 0xFF) << 8)
        else:
            self.reg[REGS[idx]] = (self.reg[REGS[idx]] & ~0xFF) | (val & 0xFF)

    def _push(self, val, size=8):
        rsp = (self.reg["rsp"] - size) & MASK64
        self.reg["rsp"] = rsp
        self._write_int(rsp, val, size)

    def _pop(self, size=8):
        val = self._read_int(self.reg["rsp"], size)
        self.reg["rsp"] = (self.reg["rsp"] + size) & MASK64
        return val

    # ---- CET shadow stack / IBT (slice C) -----------------------------
    # IA32_U_CET bits: 0 SH_STK_EN, 1 WR_SHSTK_EN, 2 ENDBR_EN,
    # 3 LEG_IW_EN, 4 NO_TRACK_EN, 5 SUPPRESS_DIS, 10..11
    # SUPPRESS.  Only SH_STK_EN / WR_SHSTK_EN / ENDBR_EN are
    # enforced; the rest are stored and read back.  The shadow
    # stack lives in ordinary guest memory (the host maps it);
    # there is no separate shadow-stack page type, so WRSS/WRUSS
    # and the implicit call/ret accesses go through the normal
    # permission checks.  Mismatches raise Trap("cp") (#CP).
    def _cet_shstk_en(self):
        return bool(self.cet_u & 1)

    def _cet_ibt_en(self):
        return bool(self.cet_u & 4)

    def _cet_call_push(self, ret_addr, start):
        if not self._cet_shstk_en():
            return
        self.ssp = (self.ssp - 8) & MASK64
        self._write_int(self.ssp, ret_addr & MASK64, 8)

    def _cet_ret_check(self, target, start):
        if not self._cet_shstk_en():
            return
        shadow = self._read_int(self.ssp, 8)
        if shadow != (target & MASK64):
            raise Trap("cp", start)
        self.ssp = (self.ssp + 8) & MASK64

    def _cet_ibt_check(self, target, start):
        """Indirect call/jmp landing pad check: with ENDBR_EN the
        target must start with ENDBR64 (F3 0F 1E FA) or ENDBR32
        (F3 0F 1E FB); anything else is #CP.  Host trampoline
        addresses are exempt (they are not guest code)."""
        if not self._cet_ibt_en() or target in self._hosts:
            return
        if self.read(target, 4) not in (b"\xf3\x0f\x1e\xfa",
                                         b"\xf3\x0f\x1e\xfb"):
            raise Trap("cp", start)

    # ---- flags / ALU ---------------------------------------------------
    def _set_szpf(self, result, bits):
        mask = (1 << bits) - 1
        result &= mask
        self.zf = result == 0
        self.sf = bool(result >> (bits - 1))
        self.pf = bin(result & 0xFF).count("1") % 2 == 0
        return result

    def _set_flags(self, result, bits, cf=False, of=False):
        self.cf, self.of = cf, of
        return self._set_szpf(result, bits)

    def _alu(self, op, a, b, bits):
        mask = (1 << bits) - 1
        a &= mask
        b &= mask
        sign = bits - 1
        if op == "add" or op == "adc":
            c = 1 if (op == "adc" and self.cf) else 0
            r = a + b + c
            self.af = bool((a ^ b ^ r) & 0x10)
            return self._set_flags(
                r, bits, r > mask,
                bool((~(a ^ b) & (a ^ r)) >> sign & 1))
        if op in ("sub", "cmp", "sbb"):
            c = 1 if (op == "sbb" and self.cf) else 0
            r = a - b - c
            self.af = bool((a ^ b ^ r) & 0x10)
            return self._set_flags(
                r & mask, bits, r < 0,
                bool(((a ^ b) & (a ^ r)) >> sign & 1))
        self.af = False
        if op == "xor":
            return self._set_flags(a ^ b, bits)
        if op in ("and", "test"):
            return self._set_flags(a & b, bits)
        if op == "or":
            return self._set_flags(a | b, bits)
        raise AssertionError(op)

    def _cond(self, cc):
        if cc == 0: return self.of
        if cc == 1: return not self.of
        if cc == 2: return self.cf
        if cc == 3: return not self.cf
        if cc == 4: return self.zf
        if cc == 5: return not self.zf
        if cc == 6: return self.cf or self.zf
        if cc == 7: return not self.cf and not self.zf
        if cc == 8: return self.sf
        if cc == 9: return not self.sf
        if cc == 10: return self.pf
        if cc == 11: return not self.pf
        if cc == 12: return self.sf != self.of
        if cc == 13: return self.sf == self.of
        if cc == 14: return self.zf or (self.sf != self.of)
        return not self.zf and (self.sf == self.of)

    def _flags_word(self):
        return (0x2 | (self.cf) | (self.pf << 2) | (self.af << 4)
                | (self.zf << 6) | (self.sf << 7) | (self.df << 10)
                | (self.of << 11))

    def _set_flags_word(self, v):
        self.cf = bool(v & 1)
        self.pf = bool(v & 4)
        self.af = bool(v & 0x10)
        self.zf = bool(v & 0x40)
        self.sf = bool(v & 0x80)
        self.df = bool(v & 0x400)
        self.of = bool(v & 0x800)

    # ---- ModRM ---------------------------------------------------------
    def _decode_modrm(self, r_bit=0, x_bit=0, b_bit=0, seg_base=0,
                      addr32=False, imm_len=0):
        """Return (reg_idx, rm_is_reg, rm_idx_or_addr).  reg_idx includes
        the R bit, so opcode-extension digit is reg_idx & 7.  imm_len
        is the immediate length following the ModRM/SIB/displacement
        (int, or callable(digit) -> int for F6/F7); RIP-relative
        addressing is relative to the end of the whole instruction."""
        modrm = self._fetch1()
        mod, reg, rm = modrm >> 6, (modrm >> 3) & 7, modrm & 7
        reg |= (r_bit << 3)
        if mod == 3:
            return reg, True, rm | (b_bit << 3)
        regs = self.reg
        if rm == 4:                       # SIB
            sib = self._fetch1()
            scale, index, base = sib >> 6, (sib >> 3) & 7, sib & 7
            addr = 0
            if not (index == 4 and not x_bit):
                addr += regs[REGS[index | (x_bit << 3)]] << scale
            if base == 5 and mod == 0:
                # no base: disp32 absolute + index*scale (RIP-relative
                # is only the no-SIB rm=5 form below)
                addr += self._fetch_int(4, signed=True)
            else:
                addr += regs[REGS[base | (b_bit << 3)]]
                if mod == 1:
                    addr += self._fetch_int(1, signed=True)
                elif mod == 2:
                    addr += self._fetch_int(4, signed=True)
        elif mod == 0 and rm == 5:        # RIP + disp32
            disp = self._fetch_int(4, signed=True)
            extra = imm_len(reg & 7) if callable(imm_len) else imm_len
            addr = self.rip + extra + disp
        else:
            addr = regs[REGS[rm | (b_bit << 3)]]
            if mod == 1:
                addr += self._fetch_int(1, signed=True)
            elif mod == 2:
                addr += self._fetch_int(4, signed=True)
        addr = (addr + seg_base) & MASK64
        if addr32:
            addr &= 0xFFFFFFFF
        return reg, False, addr

    def _rm_get(self, rm, size, rex=False):
        is_reg, val = rm
        if is_reg:
            return self._get_reg(val, size, rex)
        return self._read_int(val, size)

    def _rm_set(self, rm, val, size, rex=False):
        is_reg, where = rm
        if is_reg:
            self._set_reg(where, val, size, rex)
        else:
            self._write_int(where, val, size)

    # ---- host trampolines ----------------------------------------------
    def register_host(self, addr, fn):
        self._hosts[addr & MASK64] = fn
        return addr

    def arg(self, i):
        """Win64 integer/pointer argument i (0-based)."""
        if i < 4:
            return self.reg[("rcx", "rdx", "r8", "r9")[i]]
        # [rsp]=ret addr, [rsp+8..0x27]=shadow space, 5th arg at +0x28
        return self._read_int(self.reg["rsp"] + 0x28 + (i - 4) * 8, 8)

    def arg_f64(self, i):
        if i < 4:
            return struct.unpack("<d", (self._ymm[i] & MASK64)
                                 .to_bytes(8, "little"))[0]
        return struct.unpack("<d", self._read_int(
            self.reg["rsp"] + 0x28 + (i - 4) * 8, 8).to_bytes(8, "little"))[0]

    def arg_f32(self, i):
        if i < 4:
            return struct.unpack("<f", (self._ymm[i] & 0xFFFFFFFF)
                                 .to_bytes(4, "little"))[0]
        return struct.unpack("<f", (self._read_int(
            self.reg["rsp"] + 0x28 + (i - 4) * 8, 8) & 0xFFFFFFFF)
            .to_bytes(4, "little"))[0]

    def farg(self, i):
        """Floating argument i as double (xmm0-3 low 64 bits)."""
        return self.arg_f64(i)

    def set_return(self, v):
        self.reg["rax"] = v & MASK64

    def set_return_f64(self, v):
        self._ymm[0] = struct.unpack("<Q", struct.pack("<d", v))[0]

    def set_return_f32(self, v):
        self._ymm[0] = struct.unpack("<I", struct.pack("<f", v))[0]

    # ---- shifts ---------------------------------------------------------
    def _shift(self, digit, val, count, bits):
        mask = (1 << bits) - 1
        val &= mask
        if digit in (0, 1, 2, 3):        # rol/ror/rcl/rcr
            if digit in (2, 3):
                count %= (bits + 1)
                wide = val | (int(self.cf) << bits)
                wmask = (1 << (bits + 1)) - 1
                if count:
                    if digit == 2:
                        wide = ((wide << count) | (wide >> (bits + 1 - count))) & wmask
                    else:
                        wide = ((wide >> count) | (wide << (bits + 1 - count))) & wmask
                    self.cf = bool(wide >> bits)
                result = wide & mask
                if count == 1:
                    msb = bool(result >> (bits - 1))
                    self.of = msb ^ self.cf if digit == 2 else \
                        msb ^ bool(result >> (bits - 2)) if bits > 1 else False
                return result
            count %= bits
            if count == 0:
                return val
            if digit == 0:
                result = ((val << count) | (val >> (bits - count))) & mask
                self.cf = bool(result & 1)
            else:
                result = ((val >> count) | (val << (bits - count))) & mask
                self.cf = bool(result >> (bits - 1))
            if count == 1:
                msb = bool(result >> (bits - 1))
                self.of = (msb ^ self.cf) if digit == 0 else \
                    (msb ^ bool(result >> (bits - 2))) if bits > 1 else False
            return result
        # shl(4,6) / shr(5) / sar(7)
        if count == 0:
            return val
        if digit in (4, 6):
            self.cf = bool((val >> (bits - count)) & 1) if count <= bits else False
            result = (val << count) & mask
        elif digit == 5:
            self.cf = bool((val >> (count - 1)) & 1) if count <= bits else False
            result = (val >> count) if count < bits else 0
        else:
            sval = _sext(val, bits)
            self.cf = bool((sval >> (count - 1)) & 1)
            result = (sval >> count) & mask if count < bits else \
                (mask if sval < 0 else 0)
        self._set_szpf(result, bits)
        if count == 1:
            if digit in (4, 6):
                self.of = bool(result >> (bits - 1)) ^ self.cf
            elif digit == 5:
                self.of = bool(val >> (bits - 1))
            else:
                self.of = False
        return result

    def _muldiv(self, digit, src, size, start):
        """F6/F7 digits 4..7. size in bytes."""
        bits = size * 8
        mask = (1 << bits) - 1
        reg = self.reg
        if size == 1:
            a = reg["rax"] & 0xFF
            if digit == 4:
                r = a * src
                self._set_reg(0, r, 2)
                self.cf = self.of = r > 0xFF
            elif digit == 5:
                r = _sext(a, 8) * _sext(src, 8)
                self._set_reg(0, r & 0xFFFF, 2)
                self.cf = self.of = not (-128 <= r <= 127)
            elif digit == 6:
                if src == 0:
                    raise Trap("divide-error", start)
                q, rem = divmod(reg["rax"] & 0xFFFF, src)
                if q > 0xFF:
                    raise Trap("divide-error", start)
                self._set_reg(0, (rem << 8) | q, 2)
            else:
                if src == 0:
                    raise Trap("divide-error", start)
                dvd, dvs = _sext(reg["rax"] & 0xFFFF, 16), _sext(src, 8)
                q = abs(dvd) // abs(dvs)
                if (dvd < 0) != (dvs < 0):
                    q = -q
                rem = dvd - q * dvs
                if not (-128 <= q <= 127):
                    raise Trap("divide-error", start)
                self._set_reg(0, ((rem & 0xFF) << 8) | (q & 0xFF), 2)
            return
        lo = self._get_reg(0, size)
        hi = self._get_reg(2, size)
        if digit == 4:
            r = lo * src
            self._set_reg(0, r & mask, size)
            self._set_reg(2, (r >> bits) & mask, size)
            self.cf = self.of = (r >> bits) != 0
        elif digit == 5:
            r = _sext(lo, bits) * _sext(src, bits)
            self._set_reg(0, r & mask, size)
            self._set_reg(2, (r >> bits) & mask, size)
            self.cf = self.of = not (-(1 << (bits - 1)) <= r < (1 << (bits - 1)))
        elif digit == 6:
            if src == 0:
                raise Trap("divide-error", start)
            q, rem = divmod((hi << bits) | lo, src)
            if q > mask:
                raise Trap("divide-error", start)
            self._set_reg(0, q, size)
            self._set_reg(2, rem, size)
        else:
            if src == 0:
                raise Trap("divide-error", start)
            dvd = _sext((hi << bits) | lo, bits * 2)
            dvs = _sext(src, bits)
            q = abs(dvd) // abs(dvs)
            if (dvd < 0) != (dvs < 0):
                q = -q
            rem = dvd - q * dvs
            if not (-(1 << (bits - 1)) <= q < (1 << (bits - 1))):
                raise Trap("divide-error", start)
            self._set_reg(0, q & mask, size)
            self._set_reg(2, rem & mask, size)

    # ---- string ops ------------------------------------------------------
    def _string_op(self, op, size, rep):
        reg = self.reg
        step = -size if self.df else size
        count_reg = "rcx"
        if rep:
            n = reg[count_reg]
            if n == 0:
                return
            # bulk fast paths for the common memcpy/memset shapes
            if op in (0xA4, 0xA5) and not self.df:
                total = n * size
                src, dst = reg["rsi"], reg["rdi"]
                if not (src < dst < src + total):   # overlap replication
                    self.write(dst, self.read(src, total))
                    reg["rsi"] = (src + total) & MASK64
                    reg["rdi"] = (dst + total) & MASK64
                    reg[count_reg] = 0
                    return
            if op in (0xAA, 0xAB):
                total = n * size
                pat = (reg["rax"] & ((1 << (size * 8)) - 1)).to_bytes(size, "little")
                dst = reg["rdi"]
                if self.df:
                    self.write(dst - total + size, pat * n)
                    reg["rdi"] = (dst - total) & MASK64
                else:
                    self.write(dst, pat * n)
                    reg["rdi"] = (dst + total) & MASK64
                reg[count_reg] = 0
                return
        while True:
            if rep:
                if reg[count_reg] == 0:
                    break
                reg[count_reg] = (reg[count_reg] - 1) & MASK64
            if op in (0xA4, 0xA5):                    # movs
                v = self._read_int(reg["rsi"], size)
                self._write_int(reg["rdi"], v, size)
                reg["rsi"] = (reg["rsi"] + step) & MASK64
                reg["rdi"] = (reg["rdi"] + step) & MASK64
            elif op in (0xA6, 0xA7):                  # cmps
                a = self._read_int(reg["rsi"], size)
                b = self._read_int(reg["rdi"], size)
                self._alu("cmp", a, b, size * 8)
                reg["rsi"] = (reg["rsi"] + step) & MASK64
                reg["rdi"] = (reg["rdi"] + step) & MASK64
            elif op in (0xAA, 0xAB):                  # stos
                self._write_int(reg["rdi"], reg["rax"], size)
                reg["rdi"] = (reg["rdi"] + step) & MASK64
            elif op in (0xAC, 0xAD):                  # lods
                v = self._read_int(reg["rsi"], size)
                self._set_reg(0, v, size)
                reg["rsi"] = (reg["rsi"] + step) & MASK64
            else:                                     # scas AE/AF
                a = self._get_reg(0, size)
                b = self._read_int(reg["rdi"], size)
                self._alu("cmp", a, b, size * 8)
                reg["rdi"] = (reg["rdi"] + step) & MASK64
            if not rep:
                break
            if op in (0xA6, 0xA7, 0xAE, 0xAF):
                if rep == 0xF3 and not self.zf:       # repe: stop on ne
                    break
                if rep == 0xF2 and self.zf:           # repne: stop on eq
                    break

    # ---- main step -------------------------------------------------------
    def step(self):
        host = self._hosts.get(self.rip)
        if host is not None:
            self.executed += 1
            ret = host(self)
            if isinstance(ret, int):
                self.reg["rax"] = ret & MASK64
            self.rip = self._pop()
            self._cet_ret_check(self.rip, self.rip)
            return
        start = self.rip
        prefix = 0            # mandatory SSE prefix: 0/0x66/0xF2/0xF3
        rep = 0
        op66 = False
        addr32 = False
        seg_base = 0
        rex = 0
        rex_present = False
        while True:
            op = self._fetch1()
            if op == 0x66:
                op66 = True
                prefix = 0x66
            elif op == 0x67:
                addr32 = True
            elif op in (0xF2, 0xF3):
                rep = op
                prefix = op
            elif op == 0xF0:              # lock: single-threaded, ignore
                pass
            elif op == 0x64:
                seg_base = self.fs_base
            elif op == 0x65:
                seg_base = self.gs_base
            elif op in (0x2E, 0x36, 0x3E, 0x26):   # CS/SS/DS/ES: base 0
                seg_base = 0
            elif 0x40 <= op <= 0x4F:
                rex = op & 0x0F
                rex_present = True
            else:
                break
        self.opcode_hist[op] = self.opcode_hist.get(op, 0) + 1
        self.executed += 1
        reg = self.reg
        r_bit, x_bit, b_bit = (rex >> 2) & 1, (rex >> 1) & 1, rex & 1
        opsize = 8 if rex & 8 else (2 if op66 else 4)
        bits = opsize * 8

        def decode():
            if op in (0x80, 0x82, 0x83, 0xC0, 0xC1, 0xC6, 0x6B):
                imm_len = 1
            elif op in (0x81, 0xC7, 0x69):
                imm_len = 2 if opsize == 2 else 4
            elif op == 0xF6:
                imm_len = lambda digit: 1 if digit in (0, 1) else 0
            elif op == 0xF7:
                imm_len = lambda digit: (2 if opsize == 2 else 4) \
                    if digit in (0, 1) else 0
            else:
                imm_len = 0
            return self._decode_modrm(r_bit, x_bit, b_bit, seg_base,
                                      addr32, imm_len=imm_len)

        # VEX / EVEX (only valid with no legacy prefixes, which the loop
        # above would have eaten; compilers never prefix VEX)
        if op in (0xC4, 0xC5) and not rex_present and not op66 and not rep:
            self._exec_vex(op, start, seg_base, addr32)
            return
        if op == 0x62 and not rex_present and not op66 and not rep:
            self._exec_evex(start, seg_base, addr32)
            return

        # ALU reg/mem forms 00-3D (forms 6/7 are invalid in long mode)
        if op < 0x40 and (op & 7) <= 5:
            name = _ALU[op >> 3]
            form = op & 7
            if form <= 3:
                size = 1 if form in (0, 2) else opsize
                ridx, is_reg, rmv = decode()
                rm = (is_reg, rmv)
                if form in (0, 1):        # r/m op= r
                    r = self._alu(name, self._rm_get(rm, size, rex_present),
                                  self._get_reg(ridx, size, rex_present),
                                  size * 8)
                    if name != "cmp":
                        self._rm_set(rm, r, size, rex_present)
                else:                     # r op= r/m
                    r = self._alu(name, self._get_reg(ridx, size, rex_present),
                                  self._rm_get(rm, size, rex_present),
                                  size * 8)
                    if name != "cmp":
                        self._set_reg(ridx, r, size, rex_present)
            else:                         # accumulator, imm
                size = 1 if form == 4 else opsize
                imm = self._fetch_int(1 if size == 1 else (2 if size == 2 else 4),
                                      signed=True)
                r = self._alu(name, self._get_reg(0, size), imm, size * 8)
                if name != "cmp":
                    self._set_reg(0, r, size)
            return
        if op in (0x80, 0x81, 0x83):      # group1 imm
            size = 1 if op == 0x80 else opsize
            ridx, is_reg, rmv = decode()
            name = _ALU[ridx & 7]
            if op == 0x83:
                imm = self._fetch_int(1, signed=True)
            elif op == 0x80:
                imm = self._fetch_int(1)
            else:
                imm = self._fetch_int(2 if size == 2 else 4, signed=True)
            rm = (is_reg, rmv)
            r = self._alu(name, self._rm_get(rm, size, rex_present), imm,
                          size * 8)
            if name != "cmp":
                self._rm_set(rm, r, size, rex_present)
            return
        if op in (0x84, 0x85):            # test r/m, r
            size = 1 if op == 0x84 else opsize
            ridx, is_reg, rmv = decode()
            self._alu("test", self._rm_get((is_reg, rmv), size, rex_present),
                      self._get_reg(ridx, size, rex_present), size * 8)
            return
        if op in (0xA8, 0xA9):            # test acc, imm
            size = 1 if op == 0xA8 else opsize
            imm = self._fetch_int(1 if size == 1 else (2 if size == 2 else 4))
            self._alu("test", self._get_reg(0, size), imm, size * 8)
            return
        if op in (0x86, 0x87):            # xchg r/m, r
            size = 1 if op == 0x86 else opsize
            ridx, is_reg, rmv = decode()
            rm = (is_reg, rmv)
            a = self._rm_get(rm, size, rex_present)
            b = self._get_reg(ridx, size, rex_present)
            self._rm_set(rm, b, size, rex_present)
            self._set_reg(ridx, a, size, rex_present)
            return
        if 0x91 <= op <= 0x97:            # xchg rAX, r
            idx = (op - 0x90) | (b_bit << 3)
            a = self._get_reg(0, opsize)
            b = self._get_reg(idx, opsize)
            self._set_reg(0, b, opsize)
            self._set_reg(idx, a, opsize)
            return
        if op in (0x88, 0x89, 0x8A, 0x8B):   # mov
            size = 1 if op in (0x88, 0x8A) else opsize
            ridx, is_reg, rmv = decode()
            rm = (is_reg, rmv)
            if op in (0x88, 0x89):
                self._rm_set(rm, self._get_reg(ridx, size, rex_present),
                             size, rex_present)
            else:
                self._set_reg(ridx, self._rm_get(rm, size, rex_present),
                              size, rex_present)
            return
        if op == 0x8C:                    # mov r/m, seg (segs read as 0)
            ridx, is_reg, rmv = decode()
            self._rm_set((is_reg, rmv), 0, 2 if opsize != 8 else 8,
                         rex_present)
            return
        if op == 0x8E:                    # mov seg, r/m: ignore
            decode()
            return
        if op == 0x8D:                    # lea
            ridx, is_reg, rmv = decode()
            if is_reg:
                raise UnsupportedOpcode(op, start, "lea with mod=3")
            self._set_reg(ridx, rmv, opsize, rex_present)
            return
        if op == 0x8F:                    # pop r/m
            ridx, is_reg, rmv = decode()
            if ridx & 7:
                raise UnsupportedOpcode(op, start, "8F /digit")
            size = 2 if op66 else 8
            v = self._pop(size)
            # pop [rsp-based addr] uses rsp after increment: our decode
            # already computed the address with the old rsp, which matches
            # hardware for most forms; reg form is exact.
            self._rm_set((is_reg, rmv), v, size, rex_present)
            return
        if op in (0xC6, 0xC7):            # mov r/m, imm
            size = 1 if op == 0xC6 else opsize
            ridx, is_reg, rmv = decode()
            if ridx & 7:
                raise UnsupportedOpcode(op, start, "C6/C7 /digit")
            imm = self._fetch_int(1 if size == 1 else (2 if size == 2 else 4),
                                  signed=True)
            self._rm_set((is_reg, rmv), imm, size, rex_present)
            return
        if 0xB0 <= op <= 0xB7:            # mov r8, imm8
            idx = (op - 0xB0) | (b_bit << 3)
            self._set_reg(idx, self._fetch1(), 1, rex_present)
            return
        if 0xB8 <= op <= 0xBF:            # mov r, imm
            idx = (op - 0xB8) | (b_bit << 3)
            val = self._fetch_int(opsize if opsize != 4 else 4)
            self._set_reg(idx, val, opsize)
            return
        if op in (0xA0, 0xA1, 0xA2, 0xA3):   # mov moffs
            size = 1 if op in (0xA0, 0xA2) else opsize
            addr = (self._fetch_int(4 if addr32 else 8) + seg_base) & MASK64
            if op in (0xA0, 0xA1):
                self._set_reg(0, self._read_int(addr, size), size)
            else:
                self._write_int(addr, self._get_reg(0, size), size)
            return
        if op == 0x63:                    # movsxd r, r/m32 (r/m16 if 66)
            ridx, is_reg, rmv = decode()
            src_size = 2 if op66 else 4
            v = _sext(self._rm_get((is_reg, rmv), src_size, rex_present),
                      src_size * 8)
            self._set_reg(ridx, v, 8 if rex & 8 else 4, rex_present)
            return
        if op in (0x69, 0x6B):            # imul r, r/m, imm
            ridx, is_reg, rmv = decode()
            imm = self._fetch_int(4 if op == 0x69 else 1, signed=True) \
                if opsize != 2 else self._fetch_int(2 if op == 0x69 else 1,
                                                    signed=True)
            a = _sext(self._rm_get((is_reg, rmv), opsize, rex_present), bits)
            r = a * imm
            self._set_reg(ridx, r, opsize, rex_present)
            self.cf = self.of = not (-(1 << (bits - 1)) <= r < (1 << (bits - 1)))
            self._set_szpf(r, bits)
            return
        if 0x50 <= op <= 0x57:            # push r
            self._push(reg[REGS[(op - 0x50) | (b_bit << 3)]],
                       2 if op66 else 8)
            return
        if 0x58 <= op <= 0x5F:            # pop r
            idx = (op - 0x58) | (b_bit << 3)
            v = self._pop(2 if op66 else 8)
            if op66:
                self._set_reg(idx, v, 2)
            else:
                reg[REGS[idx]] = v
            return
        if op == 0x68:
            self._push(self._fetch_int(4, signed=True) & MASK64,
                       2 if op66 else 8)
            return
        if op == 0x6A:
            self._push(self._fetch_int(1, signed=True) & MASK64,
                       2 if op66 else 8)
            return
        if op == 0x9C:                    # pushf
            self._push(self._flags_word(), 2 if op66 else 8)
            return
        if op == 0x9D:                    # popf
            self._set_flags_word(self._pop(2 if op66 else 8))
            return
        if op == 0x9E:                    # sahf
            ah = (reg["rax"] >> 8) & 0xFF
            self.sf = bool(ah & 0x80)
            self.zf = bool(ah & 0x40)
            self.af = bool(ah & 0x10)
            self.pf = bool(ah & 0x04)
            self.cf = bool(ah & 0x01)
            return
        if op == 0x9F:                    # lahf
            v = ((self.sf << 7) | (self.zf << 6) | (self.af << 4)
                 | (self.pf << 2) | 0x02 | self.cf)
            reg["rax"] = (reg["rax"] & ~0xFF00) | (v << 8)
            return
        if op == 0xC8:                    # enter imm16, imm8
            frame = self._fetch_int(2)
            level = self._fetch1() & 31
            self._push(reg["rbp"])
            frame_ptr = reg["rsp"]
            for i in range(1, level):
                reg["rbp"] = (reg["rbp"] - 8) & MASK64
                self._push(self._read_int(reg["rbp"], 8))
            if level:
                self._push(frame_ptr)
            reg["rbp"] = frame_ptr
            reg["rsp"] = (reg["rsp"] - frame) & MASK64
            return
        if op == 0xC9:                    # leave
            reg["rsp"] = reg["rbp"]
            reg["rbp"] = self._pop()
            return
        if op == 0xE8:                    # call rel32
            rel = self._fetch_int(4, signed=True)
            self._cet_call_push(self.rip, start)
            self._push(self.rip)
            self.rip = (self.rip + rel) & MASK64
            return
        if op in (0xC2, 0xC3):            # ret [imm16]
            imm = self._fetch_int(2) if op == 0xC2 else 0
            self.rip = self._pop()
            self._cet_ret_check(self.rip, start)
            if imm:
                reg["rsp"] = (reg["rsp"] + imm) & MASK64
            return
        if op in (0xE9, 0xEB):            # jmp rel
            rel = self._fetch_int(4 if op == 0xE9 else 1, signed=True)
            self.rip = (self.rip + rel) & MASK64
            return
        if 0x70 <= op <= 0x7F:            # jcc rel8
            rel = self._fetch_int(1, signed=True)
            if self._cond(op & 0xF):
                self.rip = (self.rip + rel) & MASK64
            return
        if op in (0xE0, 0xE1, 0xE2, 0xE3):   # loopne/loope/loop/jrcxz
            rel = self._fetch_int(1, signed=True)
            if op == 0xE3:
                take = (reg["rcx"] & (0xFFFFFFFF if addr32 else MASK64)) == 0
            else:
                if addr32:
                    reg["rcx"] = (reg["rcx"] - 1) & 0xFFFFFFFF
                else:
                    reg["rcx"] = (reg["rcx"] - 1) & MASK64
                take = reg["rcx"] != 0 and (
                    op == 0xE2 or (op == 0xE1 and self.zf)
                    or (op == 0xE0 and not self.zf))
            if take:
                self.rip = (self.rip + rel) & MASK64
            return
        if op in (0xC0, 0xC1, 0xD0, 0xD1, 0xD2, 0xD3):   # shifts
            size = 1 if op in (0xC0, 0xD0, 0xD2) else opsize
            ridx, is_reg, rmv = decode()
            if op in (0xC0, 0xC1):
                count = self._fetch1()
            elif op in (0xD2, 0xD3):
                count = reg["rcx"] & 0xFF
            else:
                count = 1
            count &= 63 if size == 8 else 31
            rm = (is_reg, rmv)
            v = self._rm_get(rm, size, rex_present)
            self._rm_set(rm, self._shift(ridx & 7, v, count, size * 8),
                         size, rex_present)
            return
        if op in (0xF6, 0xF7):            # group3
            size = 1 if op == 0xF6 else opsize
            ridx, is_reg, rmv = decode()
            digit = ridx & 7
            rm = (is_reg, rmv)
            if digit in (0, 1):           # test imm
                imm = self._fetch_int(1 if size == 1 else (2 if size == 2 else 4))
                self._alu("test", self._rm_get(rm, size, rex_present), imm,
                          size * 8)
            elif digit == 2:              # not
                self._rm_set(rm, ~self._rm_get(rm, size, rex_present),
                             size, rex_present)
            elif digit == 3:              # neg
                v = self._rm_get(rm, size, rex_present)
                r = self._alu("sub", 0, v, size * 8)
                self.cf = v != 0
                self._rm_set(rm, r, size, rex_present)
            else:
                self._muldiv(digit, self._rm_get(rm, size, rex_present),
                             size, start)
            return
        if op in (0xFE, 0xFF):            # group5
            size = 1 if op == 0xFE else opsize
            ridx, is_reg, rmv = decode()
            digit = ridx & 7
            rm = (is_reg, rmv)
            if digit in (0, 1):           # inc/dec (CF preserved)
                cf = self.cf
                r = self._alu("add" if digit == 0 else "sub",
                              self._rm_get(rm, size, rex_present), 1, size * 8)
                self.cf = cf
                self._rm_set(rm, r, size, rex_present)
            elif op == 0xFF and digit == 2:    # call r/m64
                target = self._rm_get(rm, 8, rex_present) & MASK64
                self._cet_ibt_check(target, start)
                self._cet_call_push(self.rip, start)
                self._push(self.rip)
                self.rip = target
            elif op == 0xFF and digit == 4:    # jmp r/m64
                target = self._rm_get(rm, 8, rex_present) & MASK64
                self._cet_ibt_check(target, start)
                self.rip = target
            elif op == 0xFF and digit == 6:    # push r/m
                self._push(self._rm_get(rm, 2 if op66 else 8, rex_present),
                           2 if op66 else 8)
            else:
                raise UnsupportedOpcode(op, start, f"FE/FF /{digit} far")
            return
        if op == 0x90:                    # nop (incl. pause F3 90)
            return
        if op == 0x98:                    # cbw/cwde/cdqe
            if opsize == 2:
                self._set_reg(0, _sext(reg["rax"] & 0xFF, 8) & 0xFFFF, 2)
            elif opsize == 4:
                reg["rax"] = _sext(reg["rax"] & 0xFFFF, 16) & 0xFFFFFFFF
            else:
                reg["rax"] = _sext(reg["rax"] & 0xFFFFFFFF, 32) & MASK64
            return
        if op == 0x99:                    # cwd/cdq/cqo
            if opsize == 2:
                self._set_reg(2, 0xFFFF if reg["rax"] & 0x8000 else 0, 2)
            elif opsize == 4:
                reg["rdx"] = 0xFFFFFFFF if reg["rax"] & 0x80000000 else 0
            else:
                reg["rdx"] = MASK64 if reg["rax"] >> 63 else 0
            return
        if 0xA4 <= op <= 0xAF and op not in (0xA8, 0xA9):   # string ops
            size = 1 if op in (0xA4, 0xA6, 0xAA, 0xAC, 0xAE) else opsize
            self._string_op(op, size, rep)
            return
        if op == 0xD7:                    # xlat
            addr = (reg["rbx"] + (reg["rax"] & 0xFF) + seg_base) & MASK64
            self._set_reg(0, self._read_int(addr, 1), 1)
            return
        if op == 0xF4:
            raise Trap("hlt", start)
        if op == 0xF5:
            self.cf = not self.cf
            return
        if op == 0xF8:
            self.cf = False
            return
        if op == 0xF9:
            self.cf = True
            return
        if op in (0xFA, 0xFB, 0x9B):      # cli/sti/wait
            return
        if op == 0xFC:
            self.df = False
            return
        if op == 0xFD:
            self.df = True
            return
        if op == 0xCC:
            raise Trap("int3", start)
        if op == 0xCD:
            raise Trap(f"int {self._fetch1()}", start)
        if op == 0xF1:
            raise Trap("int1", start)
        if 0xD8 <= op <= 0xDF:            # x87
            self._exec_x87(op, start, seg_base, addr32)
            return
        if op == 0x0F:
            self._exec_0f(prefix, rep, rex, rex_present, op66, seg_base,
                          addr32, start)
            return
        raise UnsupportedOpcode(op, start)

    def run(self, max_steps=100000, halt_addr=None):
        """Run until RIP == halt_addr (default: sentinel pushed on stack)."""
        if halt_addr is None:
            halt_addr = 0xDEAD0000
            self._push(halt_addr)
        steps = 0
        while self.rip != halt_addr:
            if steps >= max_steps:
                raise RuntimeError(f"step limit {max_steps} exceeded")
            self.step()
            steps += 1
        return steps

    # ---- 0F escape --------------------------------------------------------
    def _exec_0f(self, prefix, rep, rex, rex_present, op66, seg_base,
                 addr32, start):
        op2 = self._fetch1()
        reg = self.reg
        r_bit, x_bit, b_bit = (rex >> 2) & 1, (rex >> 1) & 1, rex & 1
        opsize = 8 if rex & 8 else (2 if op66 else 4)
        bits = opsize * 8

        def decode():
            imm_len = 1 if op2 in (0x70, 0x71, 0x72, 0x73, 0xA4, 0xAC,
                                   0xBA, 0xC2, 0xC4, 0xC5, 0xC6) else 0
            return self._decode_modrm(r_bit, x_bit, b_bit, seg_base,
                                      addr32, imm_len=imm_len)

        if op2 in (0x38, 0x3A):
            op3 = self._fetch1()
            if op2 == 0x38 and op3 in (0xF0, 0xF1):
                ridx, is_reg, rmv = decode()
                rm = (is_reg, rmv)
                if prefix == 0xF2:        # crc32 (CRC32C)
                    src_size = 1 if op3 == 0xF0 else (2 if op66 else
                                                      (8 if rex & 8 else 4))
                    crc = self._get_reg(ridx, 8 if rex & 8 else 4) & 0xFFFFFFFF
                    data = self._rm_get(rm, src_size, rex_present) \
                        .to_bytes(src_size, "little")
                    for byte in data:
                        crc ^= byte
                        for _ in range(8):
                            crc = (crc >> 1) ^ (0x82F63B78 if crc & 1 else 0)
                    self._set_reg(ridx, crc & 0xFFFFFFFF,
                                  8 if rex & 8 else 4, rex_present)
                elif op3 == 0xF0:         # movbe r, m
                    v = self._rm_get(rm, opsize, rex_present)
                    self._set_reg(ridx, int.from_bytes(
                        v.to_bytes(opsize, "little"), "big"), opsize,
                        rex_present)
                else:                     # movbe m, r
                    v = self._get_reg(ridx, opsize, rex_present)
                    self._rm_set(rm, int.from_bytes(
                        v.to_bytes(opsize, "little"), "big"), opsize,
                        rex_present)
                return
            if op2 == 0x38 and op3 in (0xF8, 0xF9):
                # MOVDIR64B (66 0F38 F8), ENQCMD (F2) / ENQCMDS
                # (F3): copy 64 bytes from m512 to the address in
                # the reg operand (enqueue portal model: the
                # write lands in guest memory, ZF=0 = accepted).
                # MOVDIRI (0F38 F9): direct store reg -> mem.
                ridx, is_reg, rmv = decode()
                if op3 == 0xF9:
                    if is_reg or prefix:
                        raise UnsupportedOpcode(
                            op3, start, "movdiri form")
                    self._write_int(
                        rmv, self._get_reg(ridx, opsize, rex_present),
                        opsize)
                    return
                if is_reg or prefix not in (0x66, 0xF2, 0xF3):
                    raise UnsupportedOpcode(
                        op3, start, "movdir64b/enqcmd form")
                data = self.read(rmv, 64)
                self.write(reg[REGS[ridx]], data)
                if prefix in (0xF2, 0xF3):
                    self.zf = False
                return
            if op2 == 0x38 and op3 in (0xF5, 0xF6) and prefix == 0x66 \
                    and (self.read(self.rip, 1)[0] >> 6) != 3:
                # WRUSS (F5) / WRSS (F6) m, r: write to a shadow
                # stack.  The reg-reg forms are ADCX (F6) / not
                # WRUSS, so only the memory form lands here.
                # WR_SHSTK_EN gates it (U_CET for WRUSS, S_CET
                # for WRSS); without it the instruction is #GP.
                ridx, is_reg, rmv = decode()
                gate = self.cet_u if op3 == 0xF5 else self.cet_s
                if not gate & 2:
                    raise Trap("gp", start)
                size = 8 if rex & 8 else 4
                self._write_int(
                    rmv, self._get_reg(ridx, size, rex_present), size)
                return
            if self._exec_sse(prefix, op2, op3, (r_bit, x_bit, b_bit),
                              (rex >> 3) & 1, rex_present, seg_base,
                              addr32, start, None):
                return
            raise UnsupportedOpcode(op3, start, f"0F {op2:02x} {op3:02x}")
        if 0x80 <= op2 <= 0x8F:           # jcc rel32
            rel = self._fetch_int(4, signed=True)
            if self._cond(op2 & 0xF):
                self.rip = (self.rip + rel) & MASK64
            return
        if 0x40 <= op2 <= 0x4F:           # cmovcc
            ridx, is_reg, rmv = decode()
            if self._cond(op2 & 0xF):
                self._set_reg(ridx, self._rm_get((is_reg, rmv), opsize,
                                                 rex_present),
                              opsize, rex_present)
            return
        if 0x90 <= op2 <= 0x9F:           # setcc
            ridx, is_reg, rmv = decode()
            self._rm_set((is_reg, rmv), 1 if self._cond(op2 & 0xF) else 0,
                         1, rex_present)
            return
        if op2 in (0xB6, 0xB7, 0xBE, 0xBF):   # movzx/movsx
            src_size = 1 if op2 in (0xB6, 0xBE) else 2
            ridx, is_reg, rmv = decode()
            v = self._rm_get((is_reg, rmv), src_size, rex_present)
            if op2 in (0xBE, 0xBF):
                v = _sext(v, src_size * 8)
            self._set_reg(ridx, v, opsize, rex_present)
            return
        if op2 == 0xAF:                   # imul r, r/m
            ridx, is_reg, rmv = decode()
            a = _sext(self._get_reg(ridx, opsize, rex_present), bits)
            b = _sext(self._rm_get((is_reg, rmv), opsize, rex_present), bits)
            r = a * b
            self._set_reg(ridx, r, opsize, rex_present)
            self.cf = self.of = not (-(1 << (bits - 1)) <= r < (1 << (bits - 1)))
            self._set_szpf(r, bits)
            return
        if op2 in (0xBC, 0xBD):           # bsf/tzcnt, bsr/lzcnt
            ridx, is_reg, rmv = decode()
            src = self._rm_get((is_reg, rmv), opsize, rex_present)
            if prefix == 0xF3:            # tzcnt / lzcnt
                if src == 0:
                    result = bits
                    self.cf = True
                else:
                    result = (src & -src).bit_length() - 1 if op2 == 0xBC \
                        else bits - src.bit_length()
                    self.cf = False
                self._set_reg(ridx, result, opsize, rex_present)
                self._set_szpf(result, bits)
                self.of = False
            else:                         # bsf / bsr
                self.zf = src == 0
                if src:
                    result = (src & -src).bit_length() - 1 if op2 == 0xBC \
                        else src.bit_length() - 1
                    self._set_reg(ridx, result, opsize, rex_present)
            return
        if op2 == 0xB8:                   # popcnt (F3)
            if prefix != 0xF3:
                raise UnsupportedOpcode(op2, start, "0F B8 without F3")
            ridx, is_reg, rmv = decode()
            src = self._rm_get((is_reg, rmv), opsize, rex_present)
            result = bin(src).count("1")
            self._set_reg(ridx, result, opsize, rex_present)
            self._set_szpf(result, bits)
            self.cf = self.of = self.af = False
            return
        if op2 in (0xA3, 0xAB, 0xB3, 0xBB, 0xBA):   # bt/bts/btr/btc
            ridx, is_reg, rmv = decode()
            if op2 == 0xBA:
                digit = ridx & 7
                if digit < 4:
                    raise UnsupportedOpcode(op2, start, "0F BA /digit")
                kind = digit - 4
                index = self._fetch1()
                if is_reg:
                    index &= bits - 1
            else:
                kind = {0xA3: 0, 0xAB: 1, 0xB3: 2, 0xBB: 3}[op2]
                index = self._get_reg(ridx, opsize, rex_present)
                if is_reg:
                    index &= bits - 1
                else:
                    index = _sext(index, bits)
            if is_reg:
                v = self._get_reg(rmv, opsize, rex_present)
                self.cf = bool((v >> index) & 1)
                if kind == 1:
                    v |= 1 << index
                elif kind == 2:
                    v &= ~(1 << index)
                elif kind == 3:
                    v ^= 1 << index
                if kind:
                    self._set_reg(rmv, v, opsize, rex_present)
            else:
                addr = rmv + (index // 8 if op2 != 0xBA else index // 8)
                bit = index & 7
                byte = self._read_int(addr, 1)
                self.cf = bool((byte >> bit) & 1)
                if kind:
                    if kind == 1:
                        byte |= 1 << bit
                    elif kind == 2:
                        byte &= ~(1 << bit)
                    else:
                        byte ^= 1 << bit
                    self._write_int(addr, byte, 1)
            return
        if op2 in (0xC0, 0xC1):           # xadd
            size = 1 if op2 == 0xC0 else opsize
            ridx, is_reg, rmv = decode()
            rm = (is_reg, rmv)
            a = self._rm_get(rm, size, rex_present)
            b = self._get_reg(ridx, size, rex_present)
            r = self._alu("add", a, b, size * 8)
            self._rm_set(rm, r, size, rex_present)
            self._set_reg(ridx, a, size, rex_present)
            return
        if op2 in (0xB0, 0xB1):           # cmpxchg
            size = 1 if op2 == 0xB0 else opsize
            ridx, is_reg, rmv = decode()
            rm = (is_reg, rmv)
            dst = self._rm_get(rm, size, rex_present)
            acc = self._get_reg(0, size)
            self._alu("cmp", acc, dst, size * 8)
            if self.zf:
                self._rm_set(rm, self._get_reg(ridx, size, rex_present),
                             size, rex_present)
            else:
                self._set_reg(0, dst, size)
            return
        if op2 == 0xC3:                   # movnti m, r (non-temporal)
            ridx, is_reg, rmv = decode()
            if is_reg:
                raise UnsupportedOpcode(op2, start, "movnti reg form")
            self._write_int(rmv,
                            self._get_reg(ridx, opsize, rex_present),
                            opsize)
            return
        if op2 == 0xC7:                   # cmpxchg8b/16b, rdrand/rdseed,
            ridx, is_reg, rmv = decode()  # xsavec/xsaves/xrstors, rdpid
            digit = ridx & 7
            if digit in (3, 4, 5) and not is_reg and not prefix:
                # XRSTORS / XSAVEC / XSAVES (compacted format;
                # supervisor components are empty, IA32_XSS = 0,
                # so XSAVES saves the same user components)
                mask = (reg["rax"] & 0xFFFFFFFF) | \
                    ((reg["rdx"] & 0xFFFFFFFF) << 32)
                if digit == 3:
                    self._xrstor_from(rmv, mask, start,
                                      require_compacted=True)
                else:
                    self.write(rmv,
                               self._xsave_area(mask, compacted=True))
                return
            if digit == 7 and is_reg and prefix == 0xF3:
                # RDPID (F3 0F C7 /7): processor id, flags intact
                self._set_reg(rmv, 0, opsize, rex_present)
                return
            if digit == 1 and not is_reg:
                size = 16 if rex & 8 else 8
                cur = self._read_int(rmv, size)
                if rex & 8:
                    expect = reg["rax"] | (reg["rdx"] << 64)
                    new = reg["rbx"] | (reg["rcx"] << 64)
                else:
                    expect = (reg["rax"] & 0xFFFFFFFF) | \
                        ((reg["rdx"] & 0xFFFFFFFF) << 32)
                    new = (reg["rbx"] & 0xFFFFFFFF) | \
                        ((reg["rcx"] & 0xFFFFFFFF) << 32)
                self.zf = cur == expect
                if self.zf:
                    self._write_int(rmv, new, size)
                elif rex & 8:
                    reg["rax"] = cur & MASK64
                    reg["rdx"] = (cur >> 64) & MASK64
                else:
                    reg["rax"] = cur & 0xFFFFFFFF
                    reg["rdx"] = (cur >> 32) & 0xFFFFFFFF
                return
            if digit in (6, 7) and is_reg:    # rdrand / rdseed
                import os
                v = int.from_bytes(os.urandom(8), "little")
                self._set_reg(rmv, v, opsize, rex_present)
                self.cf = True
                self.zf = self.sf = self.of = self.pf = self.af = False
                return
            raise UnsupportedOpcode(op2, start, f"0F C7 /{digit}")
        if 0xC8 <= op2 <= 0xCF:           # bswap
            idx = (op2 - 0xC8) | (b_bit << 3)
            size = 4 if opsize == 2 else opsize
            v = self._get_reg(idx, size)
            self._set_reg(idx, int.from_bytes(v.to_bytes(size, "little"),
                                              "big"), size)
            return
        if op2 == 0xA2:                   # cpuid
            self._cpuid()
            return
        if op2 == 0x31:                   # rdtsc
            self._tsc = max(self._tsc + 1000, time.monotonic_ns() // 1000)
            reg["rax"] = self._tsc & 0xFFFFFFFF
            reg["rdx"] = (self._tsc >> 32) & 0xFFFFFFFF
            return
        if op2 == 0x0B:
            raise Trap("ud2", start)
        if op2 in (0xFF, 0xB9):
            raise Trap("ud0/ud1", start)
        if op2 == 0x05:
            raise Trap("syscall", start)
        if op2 in (0x06, 0x08, 0x09, 0x37):   # clts/invd/wbinvd/getsec
            return
        if op2 == 0x30:                   # wrmsr stub (XFD MSRs live)
            msr = reg["rcx"] & 0xFFFFFFFF
            val = (reg["rax"] & 0xFFFFFFFF) | \
                ((reg["rdx"] & 0xFFFFFFFF) << 32)
            if msr == 0x1C4:              # IA32_XFD
                self.xfd = val & (3 << 17)
            elif msr == 0x1C5:            # IA32_XFD_ERR
                self.xfd_err = val & (3 << 17)
            elif msr == 0x6A0:            # IA32_U_CET
                self.cet_u = val
            elif msr == 0x6A2:            # IA32_S_CET
                self.cet_s = val
            elif 0x6A4 <= msr <= 0x6A7:   # IA32_PL0..3_SSP
                self.pl_ssp[msr - 0x6A4] = val
            return
        if op2 in (0x32, 0x33):           # rdmsr/rdpmc stub
            msr = reg["rcx"] & 0xFFFFFFFF
            val = 0
            if op2 == 0x32 and msr == 0x1C4:
                val = self.xfd
            elif op2 == 0x32 and msr == 0x1C5:
                val = self.xfd_err
            elif op2 == 0x32 and msr == 0x6A0:
                val = self.cet_u
            elif op2 == 0x32 and msr == 0x6A2:
                val = self.cet_s
            elif op2 == 0x32 and 0x6A4 <= msr <= 0x6A7:
                val = self.pl_ssp[msr - 0x6A4]
            reg["rax"] = val & 0xFFFFFFFF
            reg["rdx"] = (val >> 32) & 0xFFFFFFFF
            return
        if op2 in (0x20, 0x21):           # mov r64, cr/dr
            ridx, is_reg, rmv = decode()
            self._set_reg(rmv if is_reg else ridx, 0, 8, rex_present) \
                if is_reg else None
            if is_reg:
                reg[REGS[rmv]] = 0
            return
        if op2 in (0x22, 0x23):           # mov cr/dr, r64
            decode()
            return
        if op2 in (0x00, 0x02, 0x03):     # sldt/str/..., lar, lsl
            ridx, is_reg, rmv = decode()
            if op2 in (0x02, 0x03):
                self._set_reg(ridx, 0, opsize, rex_present)
                self.zf = False
            elif (ridx & 7) in (0, 1):
                self._rm_set((is_reg, rmv), 0, 2, rex_present)
            return
        if op2 == 0x01:                   # sgdt/sidt/.../xgetbv/rdtscp
            ridx, is_reg, rmv = decode()
            digit = ridx & 7
            if prefix == 0xF3 and digit == 5 and not is_reg:
                # RSTORSSP m64: verify the restore token (bit0=1
                # 64-bit mode, bit1=0, recorded SSP 8 bytes above
                # the token), replace it with a previous-SSP
                # token (old SSP | 3) and switch SSP to it.
                # Nop while shadow stacks are disabled.
                if self._cet_shstk_en():
                    if rmv & 7:
                        raise Trap("gp", start)
                    token = self._read_int(rmv, 8)
                    home = ((token & ~1) - 8) & ~7
                    if token & 3 != 1 or home != rmv:
                        raise Trap("cp", start)
                    self._write_int(rmv, self.ssp | 3, 8)
                    self.ssp = rmv
                    self.cf = bool(token & 4)
                    self.zf = self.pf = self.af = False
                    self.of = self.sf = False
                return
            if prefix == 0xF3 and digit == 5 and is_reg \
                    and rmv in (0, 2):
                if rmv == 0:
                    # SETSSBSY: verify the supervisor token at
                    # IA32_PL0_SSP (its own address, busy bit 0
                    # clear), mark busy, SSP := IA32_PL0_SSP.
                    if self.cet_s & 1:
                        addr = self.pl_ssp[0]
                        token = self._read_int(addr, 8)
                        if token != addr:
                            raise Trap("cp", start)
                        self._write_int(addr, addr | 1, 8)
                        self.ssp = addr
                else:
                    # SAVEPREVSSP: pop the previous-SSP token at
                    # SSP (bits 1:0 = 11), leave a restore token
                    # (old SSP | 1, CF carries the 4-byte hole)
                    # at prev_ssp - 8 (aligned down).
                    if self._cet_shstk_en():
                        token = self._read_int(self.ssp, 8)
                        if token & 3 != 3:
                            raise Trap("cp", start)
                        prev = token & ~3
                        hole = 4 if self.cf else 0
                        self._write_int(
                            (prev - 8 - hole) & ~7,
                            (prev | 1) & MASK64, 8)
                        self.ssp = (self.ssp + 8) & MASK64
                return
            if is_reg:
                if digit == 2 and rmv == 0:       # xgetbv
                    # ECX=0: XCR0; ECX=1: XCR0 | IA32_XSS (XSS=0)
                    if reg["rcx"] & 0xFFFFFFFF not in (0, 1):
                        raise Trap("gp", start)
                    reg["rax"] = 0x600E7           # + XTILECFG/XTILEDATA (17/18)
                    reg["rdx"] = 0
                elif digit == 7 and rmv == 1:     # rdtscp
                    self._tsc = max(self._tsc + 1000,
                                    time.monotonic_ns() // 1000)
                    reg["rax"] = self._tsc & 0xFFFFFFFF
                    reg["rdx"] = (self._tsc >> 32) & 0xFFFFFFFF
                    reg["rcx"] = 0
                # monitor/mwait/swapgs/vmfunc/...: nop
            elif digit == 4:                      # smsw
                self._rm_set((is_reg, rmv), 0, 2, rex_present)
            return
        if op2 == 0x0D:                   # prefetch
            decode()
            return
        if 0x18 <= op2 <= 0x1F:           # hint nop / nop r/m / endbr
            ridx, is_reg, rmv = decode()
            if op2 == 0x1E and prefix == 0xF3 and is_reg \
                    and (ridx & 7) == 1:
                # RDSSPD/Q: SSP into the register; with shadow
                # stacks disabled it is a nop and the register is
                # unchanged (the detection idiom relies on that).
                if self._cet_shstk_en():
                    self._set_reg(rmv, self.ssp,
                                  8 if rex & 8 else 4, rex_present)
            return
        if op2 == 0xAE:                   # fxsave/mxcsr/fences/fsgsbase
            ridx, is_reg, rmv = decode()
            digit = ridx & 7
            if is_reg:
                if prefix == 0xF3 and digit == 5:
                    # INCSSPD/Q: SSP += (count & 0xFF) * 8;
                    # nop while shadow stacks are disabled.
                    if self._cet_shstk_en():
                        count = reg[REGS[rmv]] & 0xFF
                        self.ssp = (self.ssp + count * 8) & MASK64
                    return
                if prefix == 0xF3 and digit <= 3:
                    if digit == 0:
                        reg[REGS[rmv]] = self.fs_base
                    elif digit == 1:
                        self.fs_base = reg[REGS[rmv]]
                    elif digit == 2:
                        reg[REGS[rmv]] = self.gs_base
                    else:
                        self.gs_base = reg[REGS[rmv]]
                return                    # lfence/mfence/sfence/incsspq
            if digit == 0:                # fxsave (legacy 512)
                self.write(rmv, self._xsave_area(0x3)[:512])
            elif digit == 4:              # xsave (mask in EDX:EAX)
                mask = (self.reg["rax"] & 0xFFFFFFFF) | \
                    ((self.reg["rdx"] & 0xFFFFFFFF) << 32)
                self.write(rmv, self._xsave_area(mask))
            elif digit == 1:              # fxrstor
                area = self.read(rmv, 512)
                self.fpu_cw, self.fpu_sw = struct.unpack_from(
                    "<HH", area, 0)
                self.mxcsr = struct.unpack_from("<I", area, 24)[0]
                for i in range(16):
                    low = int.from_bytes(
                        area[160 + i * 16:176 + i * 16], "little")
                    self._ymm[i] = low
                    self._zmm[i] = (self._zmm[i]
                                    & ~((1 << 128) - 1)) | low
            elif digit == 5:              # xrstor
                mask = (self.reg["rax"] & 0xFFFFFFFF) | \
                    ((self.reg["rdx"] & 0xFFFFFFFF) << 32)
                self._xrstor_from(rmv, mask, start)
            elif digit == 6 and prefix == 0xF3:
                # CLRSSBSY m64: supervisor token must hold its
                # own address | busy(1); clear busy, SSP := 0,
                # CF=0 on success.  On mismatch CF=1, token
                # unchanged, SSP := 0 (Intel; AMD keeps SSP),
                # OF/SF/ZF/AF/PF clear either way.
                if self.cet_s & 1:
                    token = self._read_int(rmv, 8)
                    if token == (rmv | 1):
                        self._write_int(rmv, rmv, 8)
                        self.cf = False
                    else:
                        self.cf = True
                    self.ssp = 0
                    self.zf = self.pf = self.af = False
                    self.of = self.sf = False
            elif digit == 6 and prefix != 0x66:
                # xsaveopt (0F AE /6 mem; 66 /6 is clwb, handled
                # as a nop below): same standard-format area
                mask = (self.reg["rax"] & 0xFFFFFFFF) | \
                    ((self.reg["rdx"] & 0xFFFFFFFF) << 32)
                self.write(rmv, self._xsave_area(mask))
            elif digit == 2:              # ldmxcsr
                self.mxcsr = self._read_int(rmv, 4)
            elif digit == 3:              # stmxcsr
                self._write_int(rmv, self.mxcsr, 4)
            # digit 6/7: clwb/clflush/clflushopt -> nop
            return
        if self._exec_sse(prefix, 0x0F, op2, (r_bit, x_bit, b_bit),
                          (rex >> 3) & 1, rex_present, seg_base, addr32,
                          start, None):
            return
        raise UnsupportedOpcode(op2, start, f"0F {op2:02x}")

    # ---- CPUID / XSAVE -----------------------------------------------------
    # Advertised feature bits are exactly the implemented subset:
    # a guest that trusts CPUID must never reach an
    # UnsupportedOpcode for an advertised feature, and implemented
    # features are advertised so guests do not needlessly fall
    # back.  System bits with no user-mode meaning here (MSR, PAE,
    # APIC, SEP, ...) are clear.  OSXSAVE is set (xgetbv reports
    # XCR0=0x600E7) and XSAVE is implemented for the standard-
    # format components x87/SSE/AVX/opmask/ZMM_Hi256/Hi16_ZMM/
    # XTILECFG/XTILEDATA.  CET-SS (7.0 ECX.7), CET-IBT (7.0
    # EDX.20), AVX10 (7.1 EDX.19 + leaf 24H) and AMX-FP16 (7.1
    # EAX.21) / AMX-COMPLEX (7.1 EDX.8) stay clear: see the
    # module docstring for exactly what is missing behind each.
    _CPUID = {
        # (leaf, subleaf): (eax, ebx, ecx, edx)
        (0, 0): (0x1E, 0x756E6547, 0x6C65746E, 0x49656E69),  # GenuineIntel
        (1, 0): (
            0x000906E9, 0x00020800,
            # SSE3 PCLMULQDQ SSSE3 FMA CMPXCHG16B SSE4.1 SSE4.2
            # MOVBE POPCNT AES XSAVE OSXSAVE AVX F16C RDRAND
            (1 << 0) | (1 << 1) | (1 << 9) | (1 << 12) | (1 << 13)
            | (1 << 19) | (1 << 20) | (1 << 22) | (1 << 23)
            | (1 << 25) | (1 << 26) | (1 << 27) | (1 << 28)
            | (1 << 29) | (1 << 30),
            # FPU TSC CX8 CMOV MMX FXSR CLFSH SSE SSE2 HTT
            (1 << 0) | (1 << 4) | (1 << 8) | (1 << 15) | (1 << 19)
            | (1 << 23) | (1 << 24) | (1 << 25) | (1 << 26)
            | (1 << 28)),
        (7, 0): (
            1,                              # max subleaf
            # FSGSBASE BMI1 AVX2 BMI2 ERMS AVX512F AVX512DQ RDSEED
            # ADX AVX512IFMA CLFLUSHOPT CLWB AVX512CD SHA
            # AVX512BW AVX512VL
            (1 << 0) | (1 << 3) | (1 << 5) | (1 << 8) | (1 << 9)
            | (1 << 16) | (1 << 17) | (1 << 18) | (1 << 19)
            | (1 << 21) | (1 << 23) | (1 << 24) | (1 << 28)
            | (1 << 29) | (1 << 30) | (1 << 31),
            # AVX512VBMI AVX512VBMI2 GFNI VAES VPCLMULQDQ
            # AVX512VNNI AVX512BITALG AVX512VPOPCNTDQ RDPID
            # MOVDIRI MOVDIR64B ENQCMD
            (1 << 1) | (1 << 6) | (1 << 8) | (1 << 9) | (1 << 10)
            | (1 << 11) | (1 << 12) | (1 << 14) | (1 << 22)
            | (1 << 27) | (1 << 28) | (1 << 29),
            # VP2INTERSECT AMX-BF16 FP16 AMX-TILE AMX-INT8
            (1 << 8) | (1 << 22) | (1 << 23) | (1 << 24)
            | (1 << 25)),
        (7, 1): (
            # SHA512 SM3 SM4 AVX-VNNI AVX512-BF16
            (1 << 0) | (1 << 1) | (1 << 2) | (1 << 4) | (1 << 5),
            0, 0,
            1 << 4),                        # AVX-VNNI-INT8
        # XSAVE enumeration: XCR0 valid 0x600E7, standard-format
        # area 10688 bytes (legacy 512 + header 64 + AVX 256 @576
        # + opmask 64 @832 + ZMM_Hi256 512 @896 + Hi16_ZMM 1024
        # @1408 + XTILECFG 64 @2432 + XTILEDATA 8192 @2496; the
        # tile offsets sit right after Hi16_ZMM because the
        # PKRU/CET/HDC components Sapphire Rapids interleaves
        # there do not exist here).  Component subleaves are the
        # component numbers (bit positions): AVX=2, opmask=5,
        # ZMM_Hi256=6, Hi16_ZMM=7, XTILECFG=17, XTILEDATA=18
        # (3/4 are the absent MPX components).  Subleaf 1:
        # XSAVEOPT/XSAVEC/XGETBV-ECX1/XSAVES/XFD, compacted area
        # size for XCR0|XSS in EBX (also 10688: every component
        # size is a multiple of 64 and the standard offsets are
        # already packed), IA32_XSS valid bits (0) in ECX:EDX.
        (0xD, 0): (0x600E7, 10688, 10688, 0),
        (0xD, 1): ((1 << 0) | (1 << 1) | (1 << 2) | (1 << 3)
                   | (1 << 4), 10688, 0, 0),
        (0xD, 2): (256, 576, 0, 0),         # AVX component
        (0xD, 5): (64, 832, 0, 0),          # opmask
        (0xD, 6): (512, 896, 0, 0),         # ZMM_Hi256
        (0xD, 7): (1024, 1408, 0, 0),       # Hi16_ZMM
        (0xD, 17): (64, 2432, 0, 0),        # XTILECFG
        (0xD, 18): (8192, 2496, 0, 0),      # XTILEDATA
        # AMX tile information (1DH) + TMUL information (1EH):
        # palette 1 = 8 tiles of 16 rows x 64B (1024B per tile,
        # 8192B total); TMUL max K 16, max N 64 column bytes.
        # Leaf 1EH subleaf 1 (discrete AMX flags) is all zero:
        # no AMX-FP8/TRANSPOSE/TF32/AVX512/MOVRS.
        (0x1D, 0): (1, 0, 0, 0),
        (0x1D, 1): (8192 | (1024 << 16), 64 | (8 << 16), 16, 0),
        (0x1E, 0): (0, 16 | (64 << 8), 0, 0),
        (0x80000000, 0): (0x80000001, 0, 0, 0),
        (0x80000001, 0): (
            0, 0,
            (1 << 0) | (1 << 5),            # LAHF/SAHF LZCNT
            (1 << 27) | (1 << 29)),         # RDTSCP LM
    }

    def _cpuid(self):
        leaf = self.reg["rax"] & 0xFFFFFFFF
        sub = self.reg["rcx"] & 0xFFFFFFFF
        # leaves without subleaf enumeration ignore ECX; leaf 7
        # and 0xD enumerate by ECX (unknown subleaf -> zeros,
        # except leaf 7 subleaf > max repeats subleaf 0 EAX=1
        # semantics are not modelled: zeros are the safe answer)
        if leaf in (7, 0xD, 0x1D, 0x1E):
            vals = self._CPUID.get((leaf, sub), (0, 0, 0, 0))
        else:
            vals = self._CPUID.get((leaf, 0), (0, 0, 0, 0))
        (self.reg["rax"], self.reg["rbx"], self.reg["rcx"],
         self.reg["rdx"]) = vals

    # XSAVE extended components: (bit, size, standard offset).
    # Component numbers are the XCR0 bit positions.
    _XCR0_VALID = 0x600E7
    _XSAVE_SIZE = 10688
    _XSAVE_COMPONENTS = ((0x04, 256, 576), (0x20, 64, 832),
                         (0x40, 512, 896), (0x80, 1024, 1408),
                         (1 << 17, 64, 2432), (1 << 18, 8192, 2496))

    def _xsave_component_bytes(self, bit):
        if bit == 0x04:                     # AVX ymm upper halves
            return b"".join(
                ((self._ymm[i] >> 128)
                 & ((1 << 128) - 1)).to_bytes(16, "little")
                for i in range(16))
        if bit == 0x20:                     # opmask k0-7
            return b"".join(struct.pack("<Q", self.k[i])
                            for i in range(8))
        if bit == 0x40:                     # ZMM_Hi256 zmm0-15 top
            self._sync_zmm_in()
            return b"".join(
                ((self._zmm[i] >> 256)
                 & ((1 << 256) - 1)).to_bytes(32, "little")
                for i in range(16))
        if bit == 0x80:                     # Hi16_ZMM zmm16-31
            self._sync_zmm_in()
            return b"".join(self._zmm[16 + i].to_bytes(64, "little")
                            for i in range(16))
        if bit == 1 << 17:                  # XTILECFG
            return self._tile_cfg_bytes()
        return b"".join(bytes(t) for t in self.tmm)  # XTILEDATA

    def _xsave_area(self, mask, compacted=False):
        """XSAVE area for the components in mask & 0x600E7.

        Standard format: the full 10688-byte area, unrequested
        components zero-filled and clear in XSTATE_BV, XCOMP_BV 0.
        Compacted format (XSAVEC/XSAVES): only the requested
        extended components, packed in component order from offset
        576 (every component size is a multiple of 64, so the
        64-byte alignment rule never inserts padding here),
        XCOMP_BV = mask | 1<<63, and the returned area ends at
        the last packed component (576 when only legacy state is
        requested) so a partial-mask save does not write past a
        compacted-sized guest buffer.  Requested components are
        always written and set in XSTATE_BV (the hardware
        init-state omission is an optimisation XRSTOR does not
        require).  In compacted form MXCSR is written only with
        the SSE component, as on hardware.  A tile component
        whose IA32_XFD bit is set saves as its init state: zero
        bytes and clear in XSTATE_BV (its compacted slot, named
        by XCOMP_BV, is still present)."""
        mask &= self._XCR0_VALID
        bv = mask & ~self.xfd
        offsets = {}
        if compacted:
            pos = 576
            for bit, size, _std in self._XSAVE_COMPONENTS:
                if mask & bit:
                    offsets[bit] = pos
                    pos += size
            area = bytearray(max(576, pos))
        else:
            offsets = {bit: std for bit, _size, std
                       in self._XSAVE_COMPONENTS}
            area = bytearray(self._XSAVE_SIZE)
        if mask & 1:                        # x87
            struct.pack_into("<HH", area, 0, self.fpu_cw,
                             self.fpu_sw)
        if mask & 2 or not compacted:
            struct.pack_into("<I", area, 24, self.mxcsr)
        if mask & 2:                        # SSE xmm0-15 low halves
            for i in range(16):
                area[160 + i * 16:176 + i * 16] = \
                    (self._ymm[i] & ((1 << 128) - 1)).to_bytes(
                        16, "little")
        struct.pack_into("<Q", area, 512, bv)     # XSTATE_BV
        if compacted:
            struct.pack_into("<Q", area, 520,
                             mask | (1 << 63))    # XCOMP_BV
        for bit, size, _std in self._XSAVE_COMPONENTS:
            if bv & bit:
                off = offsets[bit]
                area[off:off + size] = \
                    self._xsave_component_bytes(bit)
        return bytes(area)

    def _xrstor_area(self, area, mask, start=0):
        """Restore components in mask: those set in XSTATE_BV are
        loaded, those clear go to their init state (zero,
        MXCSR/FPU defaults).  XCOMP_BV[63] selects the compacted
        layout (component slots are the XCOMP_BV bits, packed
        from 576; a requested component with no slot is
        initialised).  MXCSR: standard form loads it whenever
        SSE or AVX is requested, compacted form only with SSE
        (initialised to 0x1F80 when SSE is requested but clear
        in XSTATE_BV)."""
        mask &= self._XCR0_VALID
        bv = struct.unpack_from("<Q", area, 512)[0] & \
            self._XCR0_VALID
        xcomp = struct.unpack_from("<Q", area, 520)[0]
        compacted = bool(xcomp >> 63)
        offsets = {}
        if compacted:
            pos = 576
            for bit, size, _std in self._XSAVE_COMPONENTS:
                if xcomp & bit:
                    offsets[bit] = pos
                    pos += size
        else:
            offsets = {bit: std for bit, _size, std
                       in self._XSAVE_COMPONENTS}

        def comp(bit, size):
            if bv & bit and bit in offsets:
                off = offsets[bit]
                return area[off:off + size]
            return bytes(size)

        # An invalid XTILECFG in the area faults (#GP) before any
        # component is restored, as LDTILECFG would reject it.
        tile_cfg = None
        if mask & (1 << 17):
            if bv & (1 << 17) and (1 << 17) in offsets:
                tile_cfg = self._tile_cfg_parse(
                    comp(1 << 17, 64), start)
            else:
                tile_cfg = (0, 0, [0] * 8, [0] * 8)

        if mask & 1:
            if bv & 1:
                self.fpu_cw, self.fpu_sw = struct.unpack_from(
                    "<HH", area, 0)
            else:
                self.fpu_cw, self.fpu_sw = 0x037F, 0
        if compacted:
            if mask & 2:
                self.mxcsr = struct.unpack_from("<I", area, 24)[0] \
                    if bv & 2 else 0x1F80
        elif mask & 6:
            self.mxcsr = struct.unpack_from("<I", area, 24)[0]
        if mask & 2:
            for i in range(16):
                low = int.from_bytes(
                    area[160 + i * 16:176 + i * 16], "little") \
                    if bv & 2 else 0
                self._ymm[i] = (self._ymm[i]
                                & ~((1 << 128) - 1)) | low
                self._zmm[i] = (self._zmm[i]
                                & ~((1 << 128) - 1)) | low
        if mask & 4:
            data = comp(0x04, 256)
            for i in range(16):
                hi = int.from_bytes(data[i * 16:16 + i * 16],
                                    "little")
                self._ymm[i] = (self._ymm[i]
                                & ((1 << 128) - 1)) | (hi << 128)
                self._zmm[i] = (self._zmm[i]
                                & ~(((1 << 128) - 1) << 128)) \
                    | (hi << 128)
        if mask & 0x20:
            data = comp(0x20, 64)
            for i in range(8):
                self.k[i] = struct.unpack_from(
                    "<Q", data, i * 8)[0]
        if mask & 0x40:
            data = comp(0x40, 512)
            for i in range(16):
                top = int.from_bytes(data[i * 32:32 + i * 32],
                                     "little")
                self._zmm[i] = (self._zmm[i]
                                & ((1 << 256) - 1)) | (top << 256)
        if mask & 0x80:
            data = comp(0x80, 1024)
            for i in range(16):
                self._zmm[16 + i] = int.from_bytes(
                    data[i * 64:64 + i * 64], "little")
        if tile_cfg is not None:
            (self.tile_palette, self.tile_start_row,
             self.tile_rows, self.tile_colsb) = tile_cfg
            if self.tile_palette == 0:
                for t in self.tmm:
                    t[:] = bytes(1024)
        if mask & (1 << 18):
            data = comp(1 << 18, 8192)
            for i in range(8):
                self.tmm[i][:] = data[i * 1024:(i + 1) * 1024]

    def _xrstor_from(self, addr, mask, start,
                     require_compacted=False):
        """XRSTOR/XRSTORS from guest memory: read the legacy
        region + header first, then only the extended bytes the
        header layout actually spans (a compacted partial area
        may be far smaller than 10688 bytes)."""
        head = self.read(addr, 576)
        xcomp = struct.unpack_from("<Q", head, 520)[0]
        if require_compacted and not xcomp >> 63:
            raise Trap("gp", start)         # XRSTORS: compacted only
        if xcomp >> 63:
            size = 576 + sum(sz for bit, sz, _s
                             in self._XSAVE_COMPONENTS
                             if xcomp & bit)
        else:
            size = self._XSAVE_SIZE
        area = head if size <= 576 else \
            head + self.read(addr + 576, size - 576)
        if len(area) < self._XSAVE_SIZE:
            area = area + bytes(self._XSAVE_SIZE - len(area))
        self._xrstor_area(area, mask, start)

    # ---- SSE / AVX ---------------------------------------------------------
    @staticmethod
    def _fp_unpack(val, width, pd):
        if pd:
            return list(struct.unpack(f"<{width // 64}d",
                                      val.to_bytes(width // 8, "little")))
        return list(struct.unpack(f"<{width // 32}f",
                                  val.to_bytes(width // 8, "little")))

    @staticmethod
    def _fp_pack(vals, width, pd):
        fmt = f"<{width // 64}d" if pd else f"<{width // 32}f"
        return int.from_bytes(struct.pack(fmt, *vals), "little")

    @staticmethod
    def _lanes(val, width, lane, signed=False):
        mask = (1 << lane) - 1
        out = []
        for i in range(width // lane):
            v = (val >> (i * lane)) & mask
            out.append(_sext(v, lane) if signed else v)
        return out

    @staticmethod
    def _pack_lanes(vals, lane, width):
        mask = (1 << lane) - 1
        out = 0
        for i, v in enumerate(vals[:width // lane]):
            out |= (v & mask) << (i * lane)
        return out

    def _sse_src(self, ctx, width=None):
        width = width or ctx["width"]
        is_reg, rmv = ctx["rm"]
        if is_reg:
            return self._ymm[rmv] & ((1 << width) - 1)
        return self._read_int(rmv, width // 8)

    def _sse_a(self, ctx, width=None):
        width = width or ctx["width"]
        idx = ctx["vex"]["vvvv"] if ctx["vex"] else ctx["ridx"]
        return self._ymm[idx] & ((1 << width) - 1)

    def _sse_set_dest(self, ctx, val, width=None):
        width = width or ctx["width"]
        idx = ctx["ridx"]
        if width == 256:
            self._ymm[idx] = val & ((1 << 256) - 1)
        elif ctx["vex"]:
            self._ymm[idx] = val & ((1 << 128) - 1)
        else:                     # legacy SSE preserves ymm upper half
            self._ymm[idx] = (self._ymm[idx] & ~((1 << 128) - 1)) \
                | (val & ((1 << 128) - 1))

    def _sse_set_rm(self, ctx, val, width=None):
        width = width or ctx["width"]
        is_reg, rmv = ctx["rm"]
        if is_reg:
            if width == 256:
                self._ymm[rmv] = val & ((1 << 256) - 1)
            elif ctx["vex"]:
                self._ymm[rmv] = val & ((1 << 128) - 1)
            else:
                self._ymm[rmv] = (self._ymm[rmv] & ~((1 << 128) - 1)) \
                    | (val & ((1 << 128) - 1))
        else:
            self._write_int(rmv, val, width // 8)

    def _sse_scalar_result(self, ctx, low_val, pd):
        """Merge scalar low lane into a (dest legacy / src1 VEX)."""
        base = self._sse_a(ctx, 128)
        if pd:
            merged = (base & ~MASK64) | (low_val & MASK64)
        else:
            merged = (base & ~0xFFFFFFFF) | (low_val & 0xFFFFFFFF)
        self._sse_set_dest(ctx, merged, 128)

    @staticmethod
    def _f32_bits(x):
        return struct.unpack("<I", struct.pack("<f", x))[0]

    @staticmethod
    def _f64_bits(x):
        return struct.unpack("<Q", struct.pack("<d", x))[0]

    def _exec_sse(self, prefix, map_, op, bits3, w_bit, rex_present,
                  seg_base, addr32, start, vex):
        if map_ == 0x0F and op == 0x77:       # emms / vzeroupper/all
            if vex:
                if vex["L"]:
                    self._ymm = [0] * 16
                    self._zmm = [0] * 16 + self._zmm[16:]
                else:
                    self._ymm = [v & ((1 << 128) - 1) for v in self._ymm]
                    for i in range(16):
                        self._zmm[i] &= (1 << 128) - 1
            return True
        r_bit, x_bit, b_bit = bits3
        imm_len = 1 if map_ == 0x3A or (map_ == 0x0F and op in
                                        (0x70, 0x71, 0x72, 0x73, 0xC2,
                                         0xC4, 0xC5, 0xC6)) else 0
        ridx, is_reg, rmv = self._decode_modrm(r_bit, x_bit, b_bit,
                                               seg_base, addr32,
                                               imm_len=imm_len)
        ctx = {"prefix": prefix, "ridx": ridx, "rm": (is_reg, rmv),
               "width": 256 if (vex and vex["L"]) else 128,
               "vex": vex, "w": w_bit, "rex_present": rex_present,
               "start": start, "op": op}
        if map_ == 0x0F:
            return self._sse_0f(ctx, op)
        if map_ == 0x38:
            return self._sse_38(ctx, op)
        return self._sse_3a(ctx, op)

    def _sse_0f(self, ctx, op):
        prefix, width, vex = ctx["prefix"], ctx["width"], ctx["vex"]
        is_reg, rmv = ctx["rm"]
        # ---- moves ----
        if op in (0x10, 0x11, 0x28, 0x29, 0x6F, 0x7F, 0x2B, 0xE7):
            if op in (0x28, 0x29) and prefix in (0xF2, 0xF3):
                return False
            if op in (0x6F, 0x7F) and prefix == 0xF2:
                return False
            scalar = op in (0x10, 0x11) and prefix in (0xF2, 0xF3)
            mmx64 = op in (0x6F, 0x7F, 0xE7) and prefix == 0
            load = op in (0x10, 0x28, 0x6F)
            if scalar:
                pd = prefix == 0xF2
                size = 8 if pd else 4
                if load:
                    if is_reg:
                        low = self._ymm[rmv] & ((1 << (size * 8)) - 1)
                        self._sse_scalar_result(ctx, low, pd)
                    else:
                        self._sse_set_dest(
                            ctx, self._read_int(rmv, size), 128)
                else:
                    low = self._ymm[ctx["ridx"]] & ((1 << (size * 8)) - 1)
                    if is_reg:
                        base = self._sse_a(ctx, 128) if vex else self._ymm[rmv]
                        merged = (base & ~((1 << (size * 8)) - 1)) | low
                        self._sse_set_rm(ctx, merged, 128)
                    else:
                        self._write_int(rmv, low, size)
                return True
            w = 64 if mmx64 else width
            if load:
                self._sse_set_dest(ctx, self._sse_src(ctx, w), w)
            else:
                val = self._ymm[ctx["ridx"]] & ((1 << w) - 1)
                self._sse_set_rm(ctx, val, w)
            return True
        if op in (0x12, 0x13, 0x16, 0x17):
            if prefix == 0xF3 and op in (0x12, 0x16):   # movsldup/movshdup
                vals = self._fp_unpack(self._sse_src(ctx), width, False)
                pick = (0, 0, 2, 2) if op == 0x12 else (1, 1, 3, 3)
                out = []
                for half in range(width // 128):
                    out += [vals[half * 4 + i] for i in pick]
                self._sse_set_dest(ctx, self._fp_pack(out, width, False))
                return True
            if prefix == 0xF2 and op == 0x12:           # movddup
                if is_reg:
                    vals = self._fp_unpack(self._sse_src(ctx), width, True)
                    out = []
                    for half in range(width // 128):
                        out += [vals[half * 2], vals[half * 2]]
                else:
                    v = struct.unpack("<d", self._read_int(rmv, 8)
                                      .to_bytes(8, "little"))[0]
                    out = [v, v] * (width // 128)
                self._sse_set_dest(ctx, self._fp_pack(out, width, True))
                return True
            if prefix in (0xF2, 0xF3):
                return False
            if width == 256:
                return False
            a = self._sse_a(ctx, 128)
            if op == 0x12:
                if is_reg:                              # movhlps
                    if prefix:
                        return False
                    b = self._ymm[rmv]
                    self._sse_set_dest(
                        ctx, (b & ~MASK64) | ((a >> 64) & MASK64), 128)
                else:                                   # movlps/movlpd
                    self._sse_set_dest(
                        ctx, (a & ~MASK64) | self._read_int(rmv, 8), 128)
            elif op == 0x16:
                if is_reg:                              # movlhps
                    if prefix:
                        return False
                    b = self._ymm[rmv]
                    self._sse_set_dest(
                        ctx, (a & MASK64) | ((b & MASK64) << 64), 128)
                else:                                   # movhps/movhpd
                    self._sse_set_dest(
                        ctx, (a & MASK64) | (self._read_int(rmv, 8) << 64),
                        128)
            else:                                       # store l/h 64
                if is_reg:
                    return False
                val = self._ymm[ctx["ridx"]]
                self._write_int(rmv, val & MASK64 if op == 0x13
                                else (val >> 64) & MASK64, 8)
            return True
        if op in (0x14, 0x15):                # unpckl/h ps/pd
            if prefix in (0xF2, 0xF3):
                return False
            pd = prefix == 0x66
            a = self._fp_unpack(self._sse_a(ctx), width, pd)
            b = self._fp_unpack(self._sse_src(ctx), width, pd)
            lane = 2 if pd else 4
            out = []
            for half in range(width // 128):
                base = half * lane
                src = slice(base, base + lane // 2) if op == 0x14 \
                    else slice(base + lane // 2, base + lane)
                for x, y in zip(a[src], b[src]):
                    out += [x, y]
            self._sse_set_dest(ctx, self._fp_pack(out, width, pd))
            return True
        if op == 0x2A:                        # cvtsi2ss/sd, cvtpi2ps/pd
            if prefix in (0xF2, 0xF3):
                pd = prefix == 0xF2
                size = 8 if ctx["w"] else 4
                src = self._get_reg(rmv, size, ctx["rex_present"]) \
                    if is_reg else self._read_int(rmv, size)
                val = float(_sext(src, size * 8))
                self._sse_scalar_result(
                    ctx, self._f64_bits(val) if pd else self._f32_bits(val),
                    pd)
            else:
                pd = prefix == 0x66
                src = self._sse_src(ctx, 64)
                ints = self._lanes(src, 64, 32, signed=True)
                if pd:
                    self._sse_set_dest(
                        ctx, self._fp_pack([float(i) for i in ints], 128,
                                           True), 128)
                else:
                    base = self._sse_a(ctx, 128)
                    low = self._fp_pack([float(ints[0]), float(ints[1]),
                                         0.0, 0.0], 128, False) & MASK64
                    self._sse_set_dest(ctx, (base & ~MASK64) | low, 128)
            return True
        if op in (0x2C, 0x2D):                # cvtt/cvt ss/sd->si, ps/pd->pi
            trunc = op == 0x2C
            if prefix in (0xF2, 0xF3):
                pd = prefix == 0xF2
                src = self._sse_src(ctx, 128)
                val = self._fp_unpack(src, 128, pd)[0]
                size = 8 if ctx["w"] else 4
                if math.isnan(val) or math.isinf(val):
                    result = 1 << (size * 8 - 1)     # indefinite
                else:
                    result = int(val) if trunc else round(val)
                    lo, hi = -(1 << (size * 8 - 1)), (1 << (size * 8 - 1)) - 1
                    if not lo <= result <= hi:
                        result = lo
                self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            else:
                pd = prefix == 0x66
                vals = self._fp_unpack(self._sse_src(ctx, 128), 128, pd)[:2]
                ints = []
                for val in vals:
                    if math.isnan(val) or math.isinf(val) \
                            or not (-2**31 <= val < 2**31):
                        ints.append(-2**31)
                    else:
                        ints.append(int(val) if trunc else round(val))
                self._sse_set_dest(ctx, self._pack_lanes(ints, 32, 64), 64)
            return True
        if op in (0x2E, 0x2F):                # ucomiss/comiss (+pd forms)
            if prefix in (0xF2, 0xF3):
                return False
            pd = prefix == 0x66
            # comiss/ucomiss: first operand is the reg field even in VEX
            # form (vvvv is unused there)
            a = self._fp_unpack(self._ymm[ctx["ridx"]] & ((1 << 128) - 1),
                                128, pd)[0]
            b = self._fp_unpack(self._sse_src(ctx, 128), 128, pd)[0]
            self.of = self.sf = self.af = False
            if math.isnan(a) or math.isnan(b):
                self.zf = self.pf = self.cf = True
            elif a > b:
                self.zf = self.pf = self.cf = False
            elif a < b:
                self.zf = self.pf = False
                self.cf = True
            else:
                self.zf = True
                self.pf = self.cf = False
            return True
        if op == 0x50:                        # movmskps/pd
            if prefix in (0xF2, 0xF3) or not is_reg:
                return False
            pd = prefix == 0x66
            lane = 64 if pd else 32
            src = self._ymm[rmv] & ((1 << width) - 1)
            result = 0
            for i in range(width // lane):
                if (src >> (i * lane + lane - 1)) & 1:
                    result |= 1 << i
            self._set_reg(ctx["ridx"], result, 4, ctx["rex_present"])
            return True
        if 0x51 <= op <= 0x5F:                # FP arithmetic / converts
            return self._sse_fp(ctx, op)
        if op == 0xC2:                        # cmpps/pd/ss/sd imm8
            imm = self._fetch1() & 31
            pd = prefix in (0x66, 0xF2)
            scalar = prefix in (0xF2, 0xF3)
            a = self._fp_unpack(self._sse_a(ctx), width, pd)
            b = self._fp_unpack(self._sse_src(ctx), width, pd)
            lane = 64 if pd else 32
            out = []
            for x, y in zip(a, b):
                out.append((1 << lane) - 1 if self._cmp_pred(imm, x, y)
                           else 0)
            result = self._pack_lanes(out, lane, width)
            if scalar:
                self._sse_scalar_result(ctx, result & ((1 << lane) - 1), pd)
            else:
                self._sse_set_dest(ctx, result)
            return True
        if op == 0xC6:                        # shufps/shufpd imm8
            imm = self._fetch1()
            if prefix in (0xF2, 0xF3):
                return False
            pd = prefix == 0x66
            a = self._fp_unpack(self._sse_a(ctx), width, pd)
            b = self._fp_unpack(self._sse_src(ctx), width, pd)
            out = []
            if pd:
                for half in range(width // 128):
                    out += [a[half * 2 + (imm & 1)],
                            b[half * 2 + ((imm >> 1) & 1)]]
            else:
                for half in range(width // 128):
                    base = half * 4
                    out += [a[base + (imm & 3)], a[base + ((imm >> 2) & 3)],
                            b[base + ((imm >> 4) & 3)],
                            b[base + ((imm >> 6) & 3)]]
            self._sse_set_dest(ctx, self._fp_pack(out, width, pd))
            return True
        if op in (0xC4, 0xC5):                # pinsrw / pextrw
            imm = self._fetch1() & 7
            if op == 0xC4:
                src = self._get_reg(rmv, 2, ctx["rex_present"]) \
                    if is_reg else self._read_int(rmv, 2)
                base = self._sse_a(ctx, 128)
                merged = (base & ~(0xFFFF << (imm * 16))) | (src << (imm * 16))
                self._sse_set_dest(ctx, merged, 128)
            else:
                src = self._ymm[rmv] if is_reg else self._sse_src(ctx, 128)
                val = (src >> (imm * 16)) & 0xFFFF
                self._set_reg(ctx["ridx"], val, 4, ctx["rex_present"])
            return True
        if op == 0x6E:                        # movd/movq xmm, r/m
            size = 8 if ctx["w"] else 4
            src = self._get_reg(rmv, size, ctx["rex_present"]) \
                if is_reg else self._read_int(rmv, size)
            self._sse_set_dest(ctx, src, 128)
            return True
        if op == 0x7E:
            if prefix == 0xF3:                # movq xmm, r/m64
                src = self._ymm[rmv] & MASK64 if is_reg \
                    else self._read_int(rmv, 8)
                self._sse_set_dest(ctx, src, 128)
            elif prefix in (0, 0x66):         # movd/movq r/m, xmm
                # 66 0F 7E is MOVD r/m32, xmm (REX.W: MOVQ
                # r/m64, xmm); no prefix is the MMX form.  This
                # was previously decoded as a load into xmm,
                # which zeroed the source register and left the
                # destination untouched (MSX1PaletteQuantizer
                # read its extent_hint rect as left=stale,
                # bottom=0 and early-returned a black frame).
                size = 8 if ctx["w"] else 4
                low = self._ymm[ctx["ridx"]] & ((1 << (size * 8)) - 1)
                if is_reg:
                    self._set_reg(rmv, low, size, ctx["rex_present"])
                else:
                    self._write_int(rmv, low, size)
            else:
                return False
            return True
        if op == 0xD6:                        # movq r/m64, xmm
            if prefix not in (0, 0x66, 0xF2, 0xF3):
                return False
            low = self._ymm[ctx["ridx"]] & MASK64
            self._sse_set_rm(ctx, low, 64 if not is_reg else 128)
            return True
        if op == 0xD7:                        # pmovmskb
            if not is_reg:
                return False
            w = width if (prefix == 0x66 or vex) else 64
            src = self._ymm[rmv] & ((1 << w) - 1)
            result = 0
            for i in range(w // 8):
                if (src >> (i * 8 + 7)) & 1:
                    result |= 1 << i
            self._set_reg(ctx["ridx"], result, 4, ctx["rex_present"])
            return True
        if op == 0xE6:  # cvtdq2pd(F3)/cvttpd2dq(66)/cvtpd2dq(F2)
            if prefix == 0xF3:
                src = self._sse_src(ctx, 64 if width == 128 else 128)
                ints = self._lanes(src, 64 if width == 128 else 128,
                                   32, signed=True)
                self._sse_set_dest(
                    ctx, self._fp_pack([float(i) for i in ints], width,
                                       True), 128)
                return True
            if prefix not in (0x66, 0xF2):
                return False
            vals = self._fp_unpack(self._sse_src(ctx), width, True)
            ints = []
            for val in vals:
                if math.isnan(val) or math.isinf(val) \
                        or not (-2**31 <= val < 2**31):
                    ints.append(-2**31)
                else:
                    ints.append(int(val) if prefix == 0x66 else round(val))
            out_w = 128 if width == 256 else 64
            self._sse_set_dest(ctx, self._pack_lanes(ints, 32, out_w), 128)
            return True
        if op == 0xF0:                        # lddqu
            if prefix != 0xF2:
                return False
            self._sse_set_dest(ctx, self._sse_src(ctx))
            return True
        if op == 0xF7:                        # maskmovdqu/q
            data = self._ymm[ctx["ridx"]]
            mask = self._sse_src(ctx, 128 if prefix == 0x66 else 64)
            n = 16 if prefix == 0x66 else 8
            dst = self.reg["rdi"]
            for i in range(n):
                if (mask >> (i * 8 + 7)) & 1:
                    self._write_int(dst + i, (data >> (i * 8)) & 0xFF, 1)
            return True
        if op in (0x7C, 0x7D, 0xD0):          # hadd/hsub/addsub
            if prefix not in (0x66, 0xF2):
                return False
            pd = prefix == 0x66
            a = self._fp_unpack(self._sse_a(ctx), width, pd)
            b = self._fp_unpack(self._sse_src(ctx), width, pd)
            out = []
            lane = 2 if pd else 4
            for half in range(width // 128):
                base = half * lane
                if op == 0xD0:
                    for i in range(lane):
                        out.append(a[base + i] + b[base + i] if i % 2
                                   else a[base + i] - b[base + i])
                else:
                    sgn = 1 if op == 0x7C else -1
                    out.append(a[base] + sgn * a[base + 1])
                    if lane == 4:
                        out.append(a[base + 2] + sgn * a[base + 3])
                    out.append(b[base] + sgn * b[base + 1])
                    if lane == 4:
                        out.append(b[base + 2] + sgn * b[base + 3])
            self._sse_set_dest(ctx, self._fp_pack(out, width, pd))
            return True
        if op in (0x71, 0x72, 0x73):          # packed shift by imm8
            imm = self._fetch1()
            digit = ctx["ridx"] & 7
            lane = {0x71: 16, 0x72: 32, 0x73: 64}[op]
            w = width if (prefix == 0x66 or vex) else 64
            if vex:
                src = self._sse_src(ctx, w)
                dest_idx = vex["vvvv"]
            else:
                src = self._sse_src(ctx, w)   # rm is the dest register
                dest_idx = None
            if op == 0x73 and digit in (3, 7):    # psrldq/pslldq
                if prefix != 0x66 and not vex:
                    return False
                out = 0
                for half in range(w // 128):
                    chunk = (src >> (half * 128)) & ((1 << 128) - 1)
                    if imm >= 16:
                        chunk = 0
                    elif digit == 3:
                        chunk >>= imm * 8
                    else:
                        chunk = (chunk << (imm * 8)) & ((1 << 128) - 1)
                    out |= chunk << (half * 128)
                result = out
            elif digit in (2, 4, 6):
                vals = self._lanes(src, w, lane, signed=(digit == 4))
                out = []
                for v in vals:
                    if digit == 2:
                        out.append(0 if imm >= lane else
                                   (v & ((1 << lane) - 1)) >> imm)
                    elif digit == 4:
                        out.append(v >> min(imm, lane - 1))
                    else:
                        out.append(0 if imm >= lane else v << imm)
                result = self._pack_lanes(out, lane, w)
            else:
                return False
            if vex:
                saved = ctx["ridx"]
                ctx["ridx"] = dest_idx
                self._sse_set_dest(ctx, result, w)
                ctx["ridx"] = saved
            else:
                self._sse_set_rm(ctx, result, w)
            return True
        if op == 0x70:                        # pshufd/hw/lw/w imm8
            imm = self._fetch1()
            src = self._sse_src(ctx)
            if prefix == 0x66 or vex:
                lanes = self._lanes(src, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [lanes[base + ((imm >> (i * 2)) & 3)]
                            for i in range(4)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 32, width))
            elif prefix in (0xF2, 0xF3):
                lanes = self._lanes(src, 128, 16)
                out = list(lanes)
                base = 4 if prefix == 0xF3 else 0
                for i in range(4):
                    out[base + i] = lanes[base + ((imm >> (i * 2)) & 3)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 16, 128), 128)
            else:
                lanes = self._lanes(src, 64, 16)
                out = [lanes[(imm >> (i * 2)) & 3] for i in range(4)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 16, 64), 64)
            return True
        # packed integer ops (66 = xmm, none = MMX low-64, VEX = width)
        if self._sse_packed_int(ctx, op):
            return True
        return False

    @staticmethod
    def _cmp_pred(imm, x, y):
        unord = math.isnan(x) or math.isnan(y)
        base = imm & 7
        if imm >= 8:
            table = {8: unord or x == y, 9: unord or not x >= y,
                     10: unord or not x > y, 11: False,
                     12: not unord and x != y, 13: not unord and x >= y,
                     14: not unord and x > y, 15: True}
            if imm <= 15:
                return table[imm]
            return X86Min._cmp_pred(imm - 16, x, y)
        return (not unord and x == y, not unord and x < y,
                not unord and x <= y, unord,
                unord or x != y, unord or not x < y,
                unord or not x <= y, not unord)[base]

    def _sse_fp(self, ctx, op):
        prefix, width = ctx["prefix"], ctx["width"]
        if op in (0x54, 0x55, 0x56, 0x57):    # and/andn/or/xor ps/pd
            if prefix not in (0, 0x66):
                return False
            a = self._sse_a(ctx)
            b = self._sse_src(ctx)
            result = {0x54: a & b, 0x55: ~a & b, 0x56: a | b,
                      0x57: a ^ b}[op]
            self._sse_set_dest(ctx, result)
            return True
        if op == 0x5A:                        # converts ps<->pd, ss<->sd
            if prefix == 0:                   # cvtps2pd
                if width == 256:
                    vals = self._fp_unpack(self._sse_src(ctx, 128), 128,
                                           False)
                    self._sse_set_dest(ctx, self._fp_pack(vals, 256, True))
                else:
                    vals = self._fp_unpack(self._sse_src(ctx, 64), 64,
                                           False)
                    self._sse_set_dest(ctx, self._fp_pack(vals, 128, True),
                                       128)
            elif prefix == 0x66:              # cvtpd2ps
                vals = self._fp_unpack(self._sse_src(ctx), width, True)
                out_w = 128 if width == 256 else 64
                self._sse_set_dest(ctx, self._fp_pack(vals, out_w, False),
                                   128)
            elif prefix == 0xF3:              # cvtss2sd
                val = self._fp_unpack(self._sse_src(ctx, 128), 128, False)[0]
                self._sse_scalar_result(ctx, self._f64_bits(val), True)
            else:                             # cvtsd2ss
                val = self._fp_unpack(self._sse_src(ctx, 128), 128, True)[0]
                self._sse_scalar_result(ctx, self._f32_bits(val), False)
            return True
        if op == 0x5B:                        # cvtdq2ps/cvtps2dq/cvttps2dq
            if prefix == 0xF2:
                return False
            if prefix == 0:
                ints = self._lanes(self._sse_src(ctx), width, 32,
                                   signed=True)
                self._sse_set_dest(
                    ctx, self._fp_pack([float(i) for i in ints], width,
                                       False))
            else:
                vals = self._fp_unpack(self._sse_src(ctx), width, False)
                ints = []
                for val in vals:
                    if math.isnan(val) or math.isinf(val) \
                            or not (-2**31 <= val < 2**31):
                        ints.append(-2**31)
                    else:
                        ints.append(int(val) if prefix == 0xF3
                                    else round(val))
                self._sse_set_dest(ctx, self._pack_lanes(ints, 32, width))
            return True
        if op in (0x52, 0x53) and prefix in (0x66, 0xF2):
            return False
        pd = prefix in (0x66, 0xF2)
        scalar = prefix in (0xF2, 0xF3)
        a = self._fp_unpack(self._sse_a(ctx), width, pd)
        b = self._fp_unpack(self._sse_src(ctx), width, pd)
        out = []
        for x, y in zip(a, b):
            if op == 0x51:
                r = math.sqrt(y) if y >= 0 else float("nan")
            elif op == 0x52:
                r = 1.0 / math.sqrt(y) if y > 0 else \
                    (float("inf") if y == 0 else float("nan"))
            elif op == 0x53:
                r = 1.0 / y if y != 0 else float("inf")
            elif op == 0x58:
                r = x + y
            elif op == 0x59:
                r = x * y
            elif op == 0x5C:
                r = x - y
            elif op == 0x5D:
                r = x if x < y else y
            elif op == 0x5E:
                if y == 0:
                    r = float("nan") if x == 0 else \
                        math.copysign(float("inf"), x) * \
                        math.copysign(1.0, y)
                else:
                    r = x / y
            elif op == 0x5F:
                r = x if x > y else y
            else:
                return False
            out.append(r)
        result = self._fp_pack(out, width, pd)
        if scalar:
            lane = 64 if pd else 32
            self._sse_scalar_result(ctx, result & ((1 << lane) - 1), pd)
        else:
            self._sse_set_dest(ctx, result)
        return True

    def _sse_packed_int(self, ctx, op):
        prefix, vex = ctx["prefix"], ctx["vex"]
        if prefix in (0xF2, 0xF3):
            return False
        width = ctx["width"] if (prefix == 0x66 or vex) else 64
        a = self._sse_a(ctx, width)
        b = self._sse_src(ctx, width)

        def sat(v, lane, signed):
            if signed:
                return max(-(1 << (lane - 1)), min((1 << (lane - 1)) - 1, v))
            return max(0, min((1 << lane) - 1, v))

        def lane_op(lane, fn, signed=False):
            av = self._lanes(a, width, lane, signed)
            bv = self._lanes(b, width, lane, signed)
            return self._pack_lanes([fn(x, y) for x, y in zip(av, bv)],
                                    lane, width)

        simple = {
            0xDB: lambda: a & b, 0xDF: lambda: ~a & b,
            0xEB: lambda: a | b, 0xEF: lambda: a ^ b,
            0xFC: lambda: lane_op(8, lambda x, y: x + y),
            0xFD: lambda: lane_op(16, lambda x, y: x + y),
            0xFE: lambda: lane_op(32, lambda x, y: x + y),
            0xD4: lambda: lane_op(64, lambda x, y: x + y),
            0xF8: lambda: lane_op(8, lambda x, y: x - y),
            0xF9: lambda: lane_op(16, lambda x, y: x - y),
            0xFA: lambda: lane_op(32, lambda x, y: x - y),
            0xFB: lambda: lane_op(64, lambda x, y: x - y),
            0xEC: lambda: lane_op(8, lambda x, y: sat(x + y, 8, True), True),
            0xED: lambda: lane_op(16, lambda x, y: sat(x + y, 16, True), True),
            0xDC: lambda: lane_op(8, lambda x, y: sat(x + y, 8, False)),
            0xDD: lambda: lane_op(16, lambda x, y: sat(x + y, 16, False)),
            0xE8: lambda: lane_op(8, lambda x, y: sat(x - y, 8, True), True),
            0xE9: lambda: lane_op(16, lambda x, y: sat(x - y, 16, True), True),
            0xD8: lambda: lane_op(8, lambda x, y: sat(x - y, 8, False)),
            0xD9: lambda: lane_op(16, lambda x, y: sat(x - y, 16, False)),
            0xD5: lambda: lane_op(16, lambda x, y: (x * y) & 0xFFFF, True),
            0xE5: lambda: lane_op(16, lambda x, y: (x * y) >> 16, True),
            0xE4: lambda: lane_op(16, lambda x, y: (x * y) >> 16),
            0xE0: lambda: lane_op(8, lambda x, y: (x + y + 1) >> 1),
            0xE3: lambda: lane_op(16, lambda x, y: (x + y + 1) >> 1),
            0xDA: lambda: lane_op(8, min),
            0xDE: lambda: lane_op(8, max),
            0xEA: lambda: lane_op(16, min, True),
            0xEE: lambda: lane_op(16, max, True),
            0x74: lambda: lane_op(8, lambda x, y: 0xFF if x == y else 0),
            0x75: lambda: lane_op(16, lambda x, y: 0xFFFF if x == y else 0),
            0x76: lambda: lane_op(32, lambda x, y: 0xFFFFFFFF if x == y else 0),
            0x64: lambda: lane_op(8, lambda x, y: 0xFF if x > y else 0, True),
            0x65: lambda: lane_op(16, lambda x, y: 0xFFFF if x > y else 0, True),
            0x66: lambda: lane_op(32, lambda x, y: 0xFFFFFFFF if x > y else 0, True),
        }
        if op in simple:
            self._sse_set_dest(ctx, simple[op](), width)
            return True
        if op in (0x60, 0x61, 0x62, 0x6C, 0x68, 0x69, 0x6A, 0x6D):
            lane = {0x60: 8, 0x61: 16, 0x62: 32, 0x6C: 64,
                    0x68: 8, 0x69: 16, 0x6A: 32, 0x6D: 64}[op]
            if lane == 64 and width == 64:
                return False
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            per = 128 // lane if width >= 128 else 64 // lane
            out = []
            for base in range(0, width // lane, per):
                seg = slice(base, base + per // 2) if op in (0x60, 0x61,
                                                              0x62, 0x6C) \
                    else slice(base + per // 2, base + per)
                for x, y in zip(av[seg], bv[seg]):
                    out += [x, y]
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, width), width)
            return True
        if op in (0x63, 0x67, 0x6B):          # packsswb/packuswb/packssdw
            src_lane = 32 if op == 0x6B else 16
            dst_lane = src_lane // 2
            signed_dst = op != 0x67
            out = []
            chunk = 128 if width >= 128 else 64
            for base in range(0, width, chunk):
                for val in (a, b):
                    part = (val >> base) & ((1 << chunk) - 1)
                    lanes = self._lanes(part, chunk, src_lane, signed=True)
                    out += [sat(v, dst_lane, signed_dst) for v in lanes]
            self._sse_set_dest(ctx, self._pack_lanes(out, dst_lane, width),
                               width)
            return True
        if op in (0xD1, 0xD2, 0xD3, 0xE1, 0xE2, 0xF1, 0xF2, 0xF3):
            lane = {0xD1: 16, 0xD2: 32, 0xD3: 64, 0xE1: 16, 0xE2: 32,
                    0xF1: 16, 0xF2: 32, 0xF3: 64}[op]
            count = b & MASK64
            signed = op in (0xE1, 0xE2)
            vals = self._lanes(a, width, lane, signed)
            out = []
            for v in vals:
                if op in (0xD1, 0xD2, 0xD3):
                    out.append(0 if count >= lane else
                               (v & ((1 << lane) - 1)) >> count)
                elif signed:
                    out.append(v >> min(count, lane - 1))
                else:
                    out.append(0 if count >= lane else v << count)
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, width), width)
            return True
        if op == 0xF4:                        # pmuludq
            av = self._lanes(a, width, 32)
            bv = self._lanes(b, width, 32)
            out = [av[i] * bv[i] for i in range(0, len(av), 2)]
            self._sse_set_dest(ctx, self._pack_lanes(out, 64, width), width)
            return True
        if op == 0xF5:                        # pmaddwd
            av = self._lanes(a, width, 16, signed=True)
            bv = self._lanes(b, width, 16, signed=True)
            out = [av[i] * bv[i] + av[i + 1] * bv[i + 1]
                   for i in range(0, len(av), 2)]
            self._sse_set_dest(ctx, self._pack_lanes(out, 32, width), width)
            return True
        if op == 0xF6:                        # psadbw
            av = self._lanes(a, width, 8)
            bv = self._lanes(b, width, 8)
            out = []
            for base in range(0, len(av), 8):
                out.append(sum(abs(av[base + i] - bv[base + i])
                               for i in range(8)))
                out += [0, 0, 0]
            self._sse_set_dest(ctx, self._pack_lanes(out, 16, width), width)
            return True
        return False

    # ---- FMA / AES / PCLMUL / SHA helpers --------------------------------
    @staticmethod
    def _round_fraction_to_bits(exact, exp_bits, frac_bits, mode=0,
                                neg_zero=False):
        """Round an exact Fraction once to an IEEE binary format
        (exp_bits/frac_bits: 5/10 binary16, 8/23 binary32, 11/52
        binary64), subnormals included; returns the bit pattern.
        mode is the x86 rounding control: 0 RNE, 1 toward -inf
        (RD), 2 toward +inf (RU), 3 toward zero (RZ) -- the EVEX
        embedded-rounding LL encoding.  Overflow under a directed
        mode saturates to the largest finite on the side away from
        the rounding direction.  exact == 0 yields +0 unless
        neg_zero (callers model the exact-zero sign rules)."""
        from fractions import Fraction
        sign_bit = 1 << (exp_bits + frac_bits)
        bias = (1 << (exp_bits - 1)) - 1
        emax = bias
        emin = 1 - bias
        inf_bits = ((1 << exp_bits) - 1) << frac_bits
        max_finite = inf_bits - 1
        if exact == 0:
            return sign_bit if neg_zero else 0
        sign = 0
        if exact < 0:
            sign, exact = sign_bit, -exact

        def round_up(q, r, den):
            # whether kept magnitude q increments, given dropped
            # remainder r/den of one kept ulp (r > 0)
            if mode == 0:
                return 2 * r > den or (2 * r == den and q & 1)
            if mode == 1:                     # toward -inf
                return bool(sign)
            if mode == 2:                     # toward +inf
                return not sign
            return False                      # toward zero

        def overflow():
            if mode == 3 or (mode == 1 and not sign) or \
                    (mode == 2 and sign):
                return sign | max_finite
            return sign | inf_bits

        # exponent e with 1 <= exact / 2^e < 2
        e = exact.numerator.bit_length() - \
            exact.denominator.bit_length()
        scaled = exact / Fraction(2) ** e
        while scaled >= 2:
            scaled /= 2
            e += 1
        while scaled < 1:
            scaled *= 2
            e -= 1
        if e > emax:
            return overflow()
        if e >= emin:
            mant = scaled * (1 << frac_bits)
            q, r = divmod(mant.numerator, mant.denominator)
            if r and round_up(q, r, mant.denominator):
                q += 1
                if q >> (frac_bits + 1):
                    q >>= 1
                    e += 1
                    if e > emax:
                        return overflow()
            return sign | ((e + bias) << frac_bits) | \
                (q & ((1 << frac_bits) - 1))
        # subnormal: quantum 2^(emin-frac_bits)
        mant = exact * Fraction(2) ** (frac_bits - emin)
        q, r = divmod(mant.numerator, mant.denominator)
        if r and round_up(q, r, mant.denominator):
            q += 1
        return sign | q

    @staticmethod
    def _fraction_to_f32(exact, mode=0, neg_zero=False):
        """Round an exact Fraction once to float32; returns a
        Python float holding the float32 value."""
        bits = X86Min._round_fraction_to_bits(exact, 8, 23, mode,
                                              neg_zero)
        return struct.unpack("<f", bits.to_bytes(4, "little"))[0]

    @staticmethod
    def _fraction_to_f64(exact, mode=0, neg_zero=False):
        bits = X86Min._round_fraction_to_bits(exact, 11, 52, mode,
                                              neg_zero)
        return struct.unpack("<d", bits.to_bytes(8, "little"))[0]

    @staticmethod
    def _fp_round_exact(exact, pd, mode, neg_zero=False):
        if pd:
            return X86Min._fraction_to_f64(exact, mode, neg_zero)
        return X86Min._fraction_to_f32(exact, mode, neg_zero)

    @staticmethod
    def _fp_arith_lane(op, x, y, pd, mode):
        """One add/sub/mul/div lane rounded once under mode
        (directed embedded rounding; mode 0 also exact).  NaN
        inputs propagate as the canonical QNaN the rest of the
        interpreter produces; invalid operations likewise."""
        from fractions import Fraction
        if math.isnan(x) or math.isnan(y):
            return float("nan")
        if op in ("add", "sub"):
            yy = -y if op == "sub" else y
            if math.isinf(x) or math.isinf(yy):
                if math.isinf(x) and math.isinf(yy) and \
                        (x > 0) != (yy > 0):
                    return float("nan")
                return x if math.isinf(x) else yy
            exact = Fraction(x) + Fraction(yy)
            if exact == 0:
                x_neg = math.copysign(1.0, x) < 0
                y_neg = math.copysign(1.0, yy) < 0
                # -0 iff both terms -0, or (RD only) the exact
                # zero is a cancellation of opposite signs
                neg = (x_neg and y_neg) or \
                    (mode == 1 and x_neg != y_neg)
                return -0.0 if neg else 0.0
            return X86Min._fp_round_exact(exact, pd, mode)
        sign_neg = (math.copysign(1.0, x) < 0) != \
            (math.copysign(1.0, y) < 0)
        if op == "mul":
            if math.isinf(x) or math.isinf(y):
                if x == 0 or y == 0:
                    return float("nan")
                return -float("inf") if sign_neg else float("inf")
            exact = Fraction(x) * Fraction(y)
        else:                                 # div
            if math.isinf(x) and math.isinf(y):
                return float("nan")
            if math.isinf(x):
                return -float("inf") if sign_neg else float("inf")
            if math.isinf(y):
                return -0.0 if sign_neg else 0.0
            if y == 0:
                if x == 0:
                    return float("nan")
                return -float("inf") if sign_neg else float("inf")
            exact = Fraction(x) / Fraction(y)
        return X86Min._fp_round_exact(exact, pd, mode,
                                      neg_zero=sign_neg)

    @staticmethod
    def _fp_sqrt_lane(y, pd, mode):
        """Correctly rounded sqrt under mode, by exact neighbour
        comparison (candidate from float sqrt, refined by squared
        midpoints; directed modes pick the bracketing neighbour)."""
        from fractions import Fraction
        if math.isnan(y):
            return float("nan")
        if y < 0:
            return float("nan")
        if y == 0 or math.isinf(y):
            return y
        exact = Fraction(y)
        cand = X86Min._fp_round_exact(
            Fraction(math.sqrt(y)), pd, 0)
        # candidate bit patterns around the RN result (positive)
        if pd:
            base = struct.unpack("<Q", struct.pack("<d", cand))[0]
            to_val = lambda b: struct.unpack(
                "<d", b.to_bytes(8, "little"))[0]
        else:
            base = struct.unpack("<I", struct.pack("<f", cand))[0]
            to_val = lambda b: struct.unpack(
                "<f", b.to_bytes(4, "little"))[0]
        best = None
        for delta in range(-3, 4):
            b = base + delta
            if b <= 0:
                continue
            v = to_val(b)
            if math.isinf(v):
                continue
            sq = Fraction(v) * Fraction(v)
            if mode == 1 or mode == 3:        # RD/RZ: largest <=
                if sq <= exact and (best is None or b > best):
                    best = b
            elif mode == 2:                   # RU: smallest >=
                if sq >= exact and (best is None or b < best):
                    best = b
            else:                             # RNE via midpoint
                if best is None:
                    best = b
                    continue
                bv = to_val(best)
                mid2 = ((Fraction(v) + Fraction(bv)) / 2) ** 2
                if (v > bv and exact > mid2) or \
                        (v < bv and exact < mid2) or \
                        (exact == mid2 and b % 2 == 0
                         and best % 2 == 1):
                    best = b
        return to_val(best)

    @staticmethod
    def _round_to_int_mode(val, mode):
        """Round a finite float to an integer under mode
        (0 RNE, 1 floor, 2 ceil, 3 trunc); exact via Fraction so
        halfway cases are not double-rounded."""
        from fractions import Fraction
        exact = Fraction(val)
        if mode == 0:
            return round(exact)
        if mode == 1:
            return math.floor(exact)
        if mode == 2:
            return math.ceil(exact)
        return int(exact)

    @staticmethod
    def _fp_to_int_bits(val, mode, trunc, lane, signed):
        """One packed FP->integer convert lane as raw bits, exact:
        the finite value (a Python float holding a binary32/64
        exactly) is rounded once under mode (or truncated), and an
        out-of-range / NaN / infinite result is the integer
        indefinite 0x8000... at the lane width, signed and unsigned
        alike.  Small negatives that round/truncate to zero are in
        range for unsigned lanes (e.g. -0.5 RNE -> 0, -0.9 trunc
        -> 0); directed results below zero are not."""
        if math.isnan(val) or math.isinf(val):
            return 1 << (lane - 1)
        r = X86Min._round_to_int_mode(val, 3 if trunc else mode)
        if signed:
            lo, hi = -(1 << (lane - 1)), (1 << (lane - 1)) - 1
        else:
            lo, hi = 0, (1 << lane) - 1
        if not lo <= r <= hi:
            return 1 << (lane - 1)
        return r & ((1 << lane) - 1)

    # ---- AVX512DQ FP lane helpers (ps/pd/ss/sd) --------------------
    @staticmethod
    def _fp_format(pd):
        """(exp_bits, frac_bits, bias, sign_bit, inf_bits,
        quiet_bit) for binary64 (pd) or binary32."""
        if pd:
            return 11, 52, 1023, 1 << 63, 0x7FF << 52, 1 << 51
        return 8, 23, 127, 1 << 31, 0xFF << 23, 1 << 22

    @staticmethod
    def _fp_class_mask(bits, pd):
        """VFPCLASS imm8 class bit for one lane: 01 QNaN, 02 +0,
        04 -0, 08 +inf, 10 -inf, 20 subnormal, 40 negative
        finite, 80 SNaN.  Positive finite normals match none."""
        exp_bits, frac_bits, _bias, sign_bit, _inf, quiet = \
            X86Min._fp_format(pd)
        sign = bool(bits & sign_bit)
        exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
        frac = bits & ((1 << frac_bits) - 1)
        if exp == (1 << exp_bits) - 1:
            if frac:
                return 0x01 if frac & quiet else 0x80
            return 0x10 if sign else 0x08
        if exp == 0 and frac == 0:
            return 0x04 if sign else 0x02
        cls = 0
        if exp == 0:
            cls |= 0x20
        if sign:
            cls |= 0x40
        return cls

    @staticmethod
    def _getmant_bits(bits, pd, imm):
        """VGETMANT ps/pd/ss/sd one lane (imm8[7:4] must be 0;
        caller checks).  Same interval/sign controls as the
        binary16 form (_h_getmant), except the indefinite QNaN
        for a negative input under sign control 1x is the
        negative QNaN (host-measured 0xFFC00000 for ps)."""
        exp_bits, frac_bits, bias, sign_bit, inf_bits, quiet = \
            X86Min._fp_format(pd)
        sign = bits & sign_bit
        exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
        frac = bits & ((1 << frac_bits) - 1)
        if exp == (1 << exp_bits) - 1 and frac:
            return bits | quiet               # NaN quieted
        sc = (imm >> 2) & 3
        interv = imm & 3
        out_sign = 0 if sc & 1 else sign
        one = bias << frac_bits
        if exp == (1 << exp_bits) - 1 or (exp == 0 and frac == 0):
            if sign and sc & 2 and exp:
                return sign_bit | inf_bits | quiet
            return out_sign | one             # +/-1.0
        if sign and sc & 2:
            return sign_bit | inf_bits | quiet
        if exp == 0:                          # subnormal: normalize
            e = 1 - bias
            f = frac
            while not f & (1 << frac_bits):
                f <<= 1
                e -= 1
            frac = f & ((1 << frac_bits) - 1)
        else:
            e = exp - bias
        if interv == 0:
            out_exp = bias
        elif interv == 1:
            out_exp = bias - 1 if e & 1 else bias
        elif interv == 2:
            out_exp = bias - 1
        else:
            out_exp = bias - 1 if frac & (1 << (frac_bits - 1)) \
                else bias
        return out_sign | (out_exp << frac_bits) | frac

    @staticmethod
    def _reduce_bits(bits, pd, imm):
        """VREDUCE ps/pd/ss/sd one lane: exact
        src - ROUND(2^M*src)*2^-M, M = imm8[7:4], rounding mode
        imm8[1:0] (imm8[2] selects MXCSR, RN here) applied both
        to the integer rounding and to the final result.
        NaN quieted; +/-inf gives +0; an exact zero is -0 only
        under round-down."""
        from fractions import Fraction
        exp_bits, frac_bits, _bias, _sign, inf_bits, quiet = \
            X86Min._fp_format(pd)
        exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
        frac = bits & ((1 << frac_bits) - 1)
        if exp == (1 << exp_bits) - 1:
            return bits | quiet if frac else 0
        mode = 0 if imm & 4 else imm & 3
        m = (imm >> 4) & 0xF
        val = struct.unpack("<d" if pd else "<f",
                            bits.to_bytes(8 if pd else 4,
                                          "little"))[0]
        x = Fraction(val)
        scaled = x * (1 << m)
        if mode == 0:
            r = round(scaled)
        elif mode == 1:
            r = math.floor(scaled)
        elif mode == 2:
            r = math.ceil(scaled)
        else:
            r = int(scaled)
        exact = x - Fraction(r, 1 << m)
        return X86Min._round_fraction_to_bits(
            exact, exp_bits, frac_bits, mode, neg_zero=(mode == 1))

    @staticmethod
    def _range_bits(a_bits, b_bits, pd, imm):
        """VRANGE ps/pd/ss/sd one lane.  imm8[1:0]: 0 min,
        1 max, 2 min magnitude, 3 max magnitude (the chosen
        operand's magnitude); imm8[3:2] sign: 0 sign of src1,
        1 sign of the chosen operand, 2 positive, 3 negative.
        A signaling NaN in either operand is returned quieted
        (sign control ignored); a quiet NaN loses to the other
        operand.  -0 counts as less than +0; for magnitude
        comparisons of x and -x the minimum is -x, maximum x
        (host-measured).  Caller rejects imm8[7:4] != 0."""
        exp_bits, frac_bits, _bias, sign_bit, _inf, quiet = \
            X86Min._fp_format(pd)
        mag_mask = sign_bit - 1

        def is_nan(bits):
            return (bits & mag_mask) > _inf

        def is_snan(bits):
            return is_nan(bits) and not bits & quiet

        if is_snan(a_bits):
            return a_bits | quiet
        if is_snan(b_bits):
            return b_bits | quiet
        if is_nan(a_bits) and is_nan(b_bits):
            chosen = a_bits
        elif is_nan(a_bits):
            chosen = b_bits
        elif is_nan(b_bits):
            chosen = a_bits
        else:
            a_mag, b_mag = a_bits & mag_mask, b_bits & mag_mask
            op = imm & 3
            if op in (2, 3):                  # magnitude compare
                if a_mag != b_mag:
                    pick_a = a_mag < b_mag if op == 2 \
                        else a_mag > b_mag
                elif a_mag == 0:
                    pick_a = bool(a_bits & sign_bit) \
                        if op == 2 else not a_bits & sign_bit
                    # -0 is the minimum, +0 the maximum; when
                    # both signs agree either operand is equal
                    if (a_bits & sign_bit) == (b_bits & sign_bit):
                        pick_a = True
                else:
                    # equal magnitude, opposite signs (or equal):
                    # min magnitude picks the negative, max the
                    # positive
                    pick_a = bool(a_bits & sign_bit) \
                        if op == 2 else not a_bits & sign_bit
                    if (a_bits & sign_bit) == (b_bits & sign_bit):
                        pick_a = True
                chosen = a_bits if pick_a else b_bits
            else:                             # value compare
                def key(bits):
                    # total order with -0 < +0
                    mag = bits & mag_mask
                    return -mag - 1 if bits & sign_bit else mag
                pick_a = key(a_bits) <= key(b_bits) if op == 0 \
                    else key(a_bits) >= key(b_bits)
                chosen = a_bits if pick_a else b_bits
        sign_ctl = (imm >> 2) & 3
        if sign_ctl == 0:
            sign = a_bits & sign_bit
        elif sign_ctl == 1:
            sign = chosen & sign_bit
        elif sign_ctl == 2:
            sign = 0
        else:
            sign = sign_bit
        return sign | (chosen & mag_mask)

    @staticmethod
    def _minmax_bits(a_bits, b_bits, sign_bit, inf_bits, quiet,
                     imm):
        """AVX10.2 VMINMAX one lane (ps/pd/ph/ss/sd/sh).
        imm8[1:0]: 0 minimum, 1 maximum, 2 minimumMagnitude,
        3 maximumMagnitude; imm8[4]: 0 = IEEE minimum/maximum
        (any NaN input gives a quiet NaN), 1 = minimumNumber /
        maximumNumber (a quiet NaN loses to a number; a
        signaling NaN is returned quieted, as in VRANGE);
        imm8[3:2] sign of a non-NaN result: 0 sign of src1
        (unless src1 is NaN), 1 keep chosen sign, 2 clear,
        3 set.  -0 < +0; equal magnitudes tie-break by the
        ordinary minimum/maximum (negative wins minimum).
        Caller rejects imm8[7:5] != 0.  No AVX10.2 hardware
        exists yet to measure against; semantics follow the
        AVX10.2 specification summary (see README-hostemu)."""
        mag_mask = sign_bit - 1

        def is_nan(bits):
            return (bits & mag_mask) > inf_bits

        def is_snan(bits):
            return is_nan(bits) and not bits & quiet

        if is_snan(a_bits):
            return a_bits | quiet
        if is_snan(b_bits):
            return b_bits | quiet
        if is_nan(a_bits) or is_nan(b_bits):
            if not imm & 0x10:
                nan = a_bits if is_nan(a_bits) else b_bits
                return nan | quiet
            if is_nan(a_bits) and is_nan(b_bits):
                return a_bits | quiet
            chosen = b_bits if is_nan(a_bits) else a_bits
        else:
            a_mag, b_mag = a_bits & mag_mask, b_bits & mag_mask
            op = imm & 3
            if op in (2, 3):                  # magnitude compare
                if a_mag != b_mag:
                    pick_a = a_mag < b_mag if op == 2 \
                        else a_mag > b_mag
                elif (a_bits & sign_bit) == (b_bits & sign_bit):
                    pick_a = True
                else:
                    # equal magnitude, opposite signs (incl.
                    # +-0): minimum picks negative, maximum
                    # positive
                    pick_a = bool(a_bits & sign_bit) \
                        if op == 2 else not a_bits & sign_bit
            else:                             # value compare
                def key(bits):
                    mag = bits & mag_mask
                    return -mag - 1 if bits & sign_bit else mag
                pick_a = key(a_bits) <= key(b_bits) if op == 0 \
                    else key(a_bits) >= key(b_bits)
            chosen = a_bits if pick_a else b_bits
        sign_ctl = (imm >> 2) & 3
        if sign_ctl == 0:
            sign = chosen & sign_bit if is_nan(a_bits) \
                else a_bits & sign_bit
        elif sign_ctl == 1:
            sign = chosen & sign_bit
        elif sign_ctl == 2:
            sign = 0
        else:
            sign = sign_bit
        return sign | (chosen & mag_mask)

    @staticmethod
    def _fixup_class(bits, pd):
        """VFIXUPIMM token class 0..7: QNaN, SNaN, zero, +1.0,
        -inf, +inf, negative finite, positive finite."""
        exp_bits, frac_bits, bias, sign_bit, inf_bits, quiet = \
            X86Min._fp_format(pd)
        sign = bool(bits & sign_bit)
        exp = (bits >> frac_bits) & ((1 << exp_bits) - 1)
        frac = bits & ((1 << frac_bits) - 1)
        if exp == (1 << exp_bits) - 1:
            if frac:
                return 0 if frac & quiet else 1
            return 4 if sign else 5
        if exp == 0 and frac == 0:
            return 2
        if not sign and exp == bias and frac == 0:
            return 3                          # +1.0
        return 6 if sign else 7

    @staticmethod
    def _fixup_action(action, bits, dest_bits, pd):
        """VFIXUPIMM response action 0..15 for one lane."""
        _e, frac_bits, bias, sign_bit, inf_bits, quiet = \
            X86Min._fp_format(pd)
        one = bias << frac_bits
        if action == 0:
            return dest_bits                  # preserve dest
        if action == 1:
            return bits                       # input itself
        if action == 2:
            return bits | inf_bits | quiet    # input as QNaN
        if action == 3:
            return sign_bit | inf_bits | quiet
        if action == 4:
            return sign_bit | inf_bits
        if action == 5:
            return inf_bits
        if action == 6:
            return (bits & sign_bit) | inf_bits
        if action == 7:
            return sign_bit                   # -0
        if action == 8:
            return 0                          # +0
        if action == 9:
            return sign_bit | one             # -1
        if action == 10:
            return one                        # +1
        if action == 11:
            return (bias - 1) << frac_bits    # 0.5
        if action == 12:                      # 90.0
            return 0x4056800000000000 if pd else 0x42B40000
        if action == 13:                      # pi/2
            return 0x3FF921FB54442D18 if pd else 0x3FC90FDB
        if action == 14:
            return inf_bits - 1               # largest finite
        return sign_bit | (inf_bits - 1)

    @staticmethod
    def _rcp14_bits(bits, pd, rsqrt):
        """VRCP14/VRSQRT14 ps/pd/ss/sd one lane: the exact
        reciprocal / reciprocal square root rounded to nearest
        (inside the architectural 2^-14 relative error bound;
        not bit-identical to the hardware approximation).
        Special values follow the hardware: rcp(+/-0)=+/-inf,
        rcp(+/-inf)=+/-0, rsqrt(-x)=QNaN indefinite for x>0
        (including -inf), rsqrt(+/-0)=+/-inf."""
        from fractions import Fraction
        exp_bits, frac_bits, _bias, sign_bit, inf_bits, quiet = \
            X86Min._fp_format(pd)
        sign = bits & sign_bit
        mag = bits & (sign_bit - 1)
        if mag > inf_bits:                    # NaN quieted
            return bits | quiet
        if rsqrt and sign and mag:
            return sign_bit | inf_bits | quiet
        if mag == 0:
            return sign | inf_bits
        if mag == inf_bits:
            return sign if not rsqrt else 0
        val = struct.unpack("<d" if pd else "<f",
                            bits.to_bytes(8 if pd else 4,
                                          "little"))[0]
        if not rsqrt:
            return X86Min._round_fraction_to_bits(
                Fraction(1) / Fraction(val), exp_bits, frac_bits,
                0, neg_zero=bool(sign))
        # exact-rounded 1/sqrt(val) by neighbour comparison,
        # mirroring the binary16 path
        cand = X86Min._round_fraction_to_bits(
            Fraction(1.0 / math.sqrt(val)), exp_bits, frac_bits)
        exact = Fraction(val)
        best = cand
        for delta in (-2, -1, 1, 2):
            trial = cand + delta
            if not 0 < trial < inf_bits:
                continue
            tv = Fraction(struct.unpack(
                "<d" if pd else "<f",
                trial.to_bytes(8 if pd else 4, "little"))[0])
            bv = Fraction(struct.unpack(
                "<d" if pd else "<f",
                best.to_bytes(8 if pd else 4, "little"))[0])
            mid = (tv + bv) / 2
            threshold = Fraction(1) / (mid * mid)
            if (tv > bv and exact < threshold) or \
                    (tv < bv and exact > threshold):
                best = trial
        return best

    @staticmethod
    def _fma_lane(a, b, c, pd, negate_prod=False, subtract=False,
                  mode=0):
        """Single-rounding fused multiply-add: exact Fraction product+sum,
        rounded once to float64 (pd) or float32 (ps)."""
        from fractions import Fraction
        if math.isnan(a) or math.isnan(b) or math.isnan(c):
            return float("nan")
        if math.isinf(a) or math.isinf(b):
            if a == 0 or b == 0:
                return float("nan")
            prod = math.copysign(float("inf"), a) * math.copysign(1.0, b)
            if negate_prod:
                prod = -prod
            add = -c if subtract else c
            if math.isinf(add) and (add > 0) != (prod > 0):
                return float("nan")
            return prod
        if math.isinf(c):
            return -c if subtract else c
        exact = Fraction(a) * Fraction(b)
        if negate_prod:
            exact = -exact
        exact += -Fraction(c) if subtract else Fraction(c)
        if exact == 0:
            # sign of exact zero: -0 only when both terms are -0
            prod_neg = (math.copysign(1.0, a) * math.copysign(1.0, b) < 0) \
                != negate_prod
            add_neg = (math.copysign(1.0, c) < 0) != subtract
            neg = (prod_neg and add_neg) or \
                (mode == 1 and prod_neg != add_neg)
            return -0.0 if neg else 0.0
        return X86Min._fp_round_exact(exact, pd, mode)

    def _fma_exec(self, op, dest_vals, src1_vals, src2_vals, pd, scalar,
                  mode=0):
        """op 0x96-0xBF FMA family.  dest/src1(vvvv)/src2(rm) lane lists.
        Returns result lane list (scalar: only lane 0 meaningful)."""
        form = (op >> 4) & 3              # 9=132, A=213, B=231
        kind = op & 0x0F
        out = []
        for i, (d, s1, s2) in enumerate(zip(dest_vals, src1_vals,
                                            src2_vals)):
            if form == 1:                 # 132: d*s2 + s1
                x, y, c = d, s2, s1
            elif form == 2:               # 213: s1*d + s2
                x, y, c = s1, d, s2
            else:                         # 231: s1*s2 + d
                x, y, c = s1, s2, d
            if kind in (0x8, 0x9):        # fmadd
                neg, sub = False, False
            elif kind in (0xA, 0xB):      # fmsub
                neg, sub = False, True
            elif kind in (0xC, 0xD):      # fnmadd
                neg, sub = True, False
            elif kind in (0xE, 0xF):      # fnmsub
                neg, sub = True, True
            elif kind == 0x6:             # fmaddsub: even sub, odd add
                neg, sub = False, (i % 2 == 0)
            elif kind == 0x7:             # fmsubadd: even add, odd sub
                neg, sub = False, (i % 2 == 1)
            else:
                return None
            out.append(self._fma_lane(x, y, c, pd, neg, sub, mode))
        return out

    # ---- GFNI / binary16 helpers --------------------------------------
    @staticmethod
    def _gf_mul8(a, b):
        """GF(2^8) multiply, AES polynomial x^8+x^4+x^3+x+1 (0x11B)."""
        r = 0
        while b:
            if b & 1:
                r ^= a
            a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
            b >>= 1
        return r

    @staticmethod
    def _gf_inv8(a):
        if a == 0:
            return 0
        r, base, e = 1, a, 254
        while e:
            if e & 1:
                r = X86Min._gf_mul8(r, base)
            base = X86Min._gf_mul8(base, base)
            e >>= 1
        return r

    @staticmethod
    def _gf_affine_byte(x, matrix_qword, imm, inverse):
        """One GF2P8AFFINEQB/INVQB byte: optional GF inverse, then
        output bit (7-i) = parity(matrix byte i & x), XOR imm8.
        Orientation verified against native GFNI execution."""
        if inverse:
            x = X86Min._gf_inv8(x)
        out = 0
        for i in range(8):
            row = (matrix_qword >> (8 * i)) & 0xFF
            if bin(row & x).count("1") & 1:
                out |= 1 << (7 - i)
        return out ^ imm

    @staticmethod
    def _gfni_exec(kind, src1, src2, width, imm=0):
        """kind: 'mul' | 'affine' | 'affineinv'.  src1 = input bytes,
        src2 = multiplier bytes (mul) or per-qword matrix (affine)."""
        out = 0
        for base in range(0, width, 64):
            a = (src1 >> base) & MASK64
            b = (src2 >> base) & MASK64
            for k in range(8):
                x = (a >> (8 * k)) & 0xFF
                if kind == "mul":
                    y = X86Min._gf_mul8(x, (b >> (8 * k)) & 0xFF)
                else:
                    y = X86Min._gf_affine_byte(
                        x, b, imm, kind == "affineinv")
                out |= y << (base + 8 * k)
        return out

    @staticmethod
    def _h_to_float(bits):
        return struct.unpack("<e", (bits & 0xFFFF).to_bytes(2, "little"))[0]

    @staticmethod
    def _h_is_nan(bits):
        return (bits & 0x7C00) == 0x7C00 and (bits & 0x03FF) != 0

    @staticmethod
    def _fraction_to_h_bits(exact, neg_zero=False, mode=0):
        """Round an exact Fraction once to binary16 (subnormals
        included); returns the 16-bit pattern.  mode is the x86
        rounding control: 0 RNE, 1 toward -inf, 2 toward +inf,
        3 toward zero.  exact == 0 yields +0 unless neg_zero
        (directed modes do not change an exact zero here; callers
        that model a subtraction set neg_zero themselves)."""
        return X86Min._round_fraction_to_bits(exact, 5, 10, mode,
                                              neg_zero)

    @staticmethod
    def _float_to_h_bits(x, mode=0):
        if math.isnan(x):
            return 0x7E00
        if math.isinf(x):
            return 0xFC00 if x < 0 else 0x7C00
        from fractions import Fraction
        return X86Min._fraction_to_h_bits(
            Fraction(x), neg_zero=math.copysign(1.0, x) < 0,
            mode=mode)

    @staticmethod
    def _h_arith(op, a_bits, b_bits, mode=0):
        """Binary16 add/sub/mul/div/min/max with single rounding.
        NaN inputs are quieted and propagated (src1 first, then
        src2 -- the x86 source-NaN rule for these forms); invalid
        operations produce QNaN 0x7E00."""
        from fractions import Fraction
        for bits in (a_bits, b_bits):
            if X86Min._h_is_nan(bits):
                return bits | 0x0200
        a = X86Min._h_to_float(a_bits)
        b = X86Min._h_to_float(b_bits)
        if op in ("min", "max"):
            # MINPH/MAXPH: if either is NaN (handled above) or the
            # values are equal, the result is src2.
            if a == b:
                return b_bits
            pick_a = a < b if op == "min" else a > b
            return a_bits if pick_a else b_bits
        a_inf, b_inf = math.isinf(a), math.isinf(b)
        if op == "add" or op == "sub":
            bb = -b if op == "sub" else b
            if a_inf or b_inf:
                if a_inf and b_inf and (a > 0) != (bb > 0):
                    return 0x7E00
                return a_bits if a_inf else \
                    (b_bits ^ (0x8000 if op == "sub" else 0))
            exact = Fraction(a) + Fraction(bb)
            if exact == 0:
                a_neg = math.copysign(1.0, a) < 0
                b_neg = math.copysign(1.0, bb) < 0
                neg_zero = (a_neg and b_neg) or \
                    (mode == 1 and a_neg != b_neg)
                return 0x8000 if neg_zero else 0
            return X86Min._fraction_to_h_bits(exact, mode=mode)
        if op == "mul":
            sign = (a_bits ^ b_bits) & 0x8000
            if a_inf or b_inf:
                if a == 0 or b == 0:
                    return 0x7E00
                return sign | 0x7C00
            exact = Fraction(a) * Fraction(b)
            return X86Min._fraction_to_h_bits(
                exact, neg_zero=bool(sign), mode=mode)
        # div
        sign = (a_bits ^ b_bits) & 0x8000
        if a_inf and b_inf:
            return 0x7E00
        if a_inf:
            return sign | 0x7C00
        if b_inf:
            return sign
        if b == 0:
            return 0x7E00 if a == 0 else sign | 0x7C00
        exact = Fraction(a) / Fraction(b)
        return X86Min._fraction_to_h_bits(
            exact, neg_zero=bool(sign), mode=mode)

    @staticmethod
    def _h_unary(op, a_bits, mode=0):
        """sqrt/rcp/rsqrt/getexp on one binary16 lane.  rcp/rsqrt
        are exact-rounded (see module docstring)."""
        from fractions import Fraction
        if X86Min._h_is_nan(a_bits):
            return a_bits | 0x0200
        a = X86Min._h_to_float(a_bits)
        sign = a_bits & 0x8000
        if op == "sqrt":
            if a < 0:
                return 0x7E00
            if a == 0 or math.isinf(a):
                return a_bits
            # correctly rounded sqrt: candidate from float sqrt,
            # then exact neighbour comparison via Fraction squares
            cand = X86Min._float_to_h_bits(math.sqrt(a))
            exact = Fraction(a)
            best = None
            for delta in range(-3, 4):
                trial = cand + delta
                if not 0 < trial < 0x7C00:
                    continue
                tv = Fraction(X86Min._h_to_float(trial))
                if mode in (1, 3):            # RD/RZ: largest <=
                    if tv * tv <= exact and \
                            (best is None or trial > best):
                        best = trial
                elif mode == 2:               # RU: smallest >=
                    if tv * tv >= exact and \
                            (best is None or trial < best):
                        best = trial
                else:
                    if best is None:
                        best = trial
                        continue
                    bv = Fraction(X86Min._h_to_float(best))
                    # compare |sqrt(exact)-tv| vs |sqrt(exact)-bv|
                    # via squared midpoint ((tv+bv)/2)^2
                    mid2 = ((tv + bv) / 2) ** 2
                    if (tv > bv and exact > mid2) or \
                            (tv < bv and exact < mid2) or \
                            (exact == mid2 and trial % 2 == 0
                             and best % 2 == 1):
                        best = trial
            return best
        if op == "rcp":
            if a == 0:
                return sign | 0x7C00
            if math.isinf(a):
                return sign
            return X86Min._fraction_to_h_bits(
                Fraction(1) / Fraction(a), neg_zero=bool(sign))
        if op == "rsqrt":
            if a < 0:
                return 0x7E00
            if a == 0:
                return sign | 0x7C00
            if math.isinf(a):
                return 0
            # exact-rounded 1/sqrt(a) via neighbour comparison on
            # reciprocals: candidate from float, refine exactly
            cand = X86Min._float_to_h_bits(1.0 / math.sqrt(a))
            exact = Fraction(a)
            best = cand
            for delta in (-2, -1, 1, 2):
                trial = cand + delta
                if not 0 < trial < 0x7C00:
                    continue
                tv = Fraction(X86Min._h_to_float(trial))
                bv = Fraction(X86Min._h_to_float(best))
                # 1/sqrt(exact) vs midpoint m: closer to tv iff
                # exact vs 1/m^2 flips accordingly
                mid = (tv + bv) / 2
                threshold = Fraction(1) / (mid * mid)
                if (tv > bv and exact < threshold) or \
                        (tv < bv and exact > threshold):
                    best = trial
            return best
        if op == "getexp":
            if math.isinf(a):
                return 0x7C00
            if a == 0:
                return 0xFC00
            _m, e = math.frexp(abs(a))
            return X86Min._float_to_h_bits(float(e - 1))
        raise AssertionError(op)

    @staticmethod
    def _h_fma(a_bits, b_bits, c_bits, negate_prod=False,
               subtract=False, mode=0):
        """Single-rounding binary16 fused multiply-add."""
        from fractions import Fraction
        for bits in (a_bits, b_bits, c_bits):
            if X86Min._h_is_nan(bits):
                return bits | 0x0200
        a = X86Min._h_to_float(a_bits)
        b = X86Min._h_to_float(b_bits)
        c = X86Min._h_to_float(c_bits)
        prod_sign = ((a_bits ^ b_bits) & 0x8000) != 0
        if negate_prod:
            prod_sign = not prod_sign
        add = -c if subtract else c
        if math.isinf(a) or math.isinf(b):
            if a == 0 or b == 0:
                return 0x7E00
            if math.isinf(add) and (add > 0) == prod_sign:
                return 0x7E00
            return (0x8000 if prod_sign else 0) | 0x7C00
        if math.isinf(c):
            return (c_bits ^ (0x8000 if subtract else 0)) & 0xFFFF
        exact = Fraction(a) * Fraction(b)
        if negate_prod:
            exact = -exact
        exact += Fraction(add)
        if exact == 0:
            add_neg = math.copysign(1.0, add) < 0
            neg_zero = (prod_sign and add_neg) or \
                (mode == 1 and prod_sign != add_neg)
            return 0x8000 if neg_zero else 0
        return X86Min._fraction_to_h_bits(exact, mode=mode)

    @staticmethod
    def _h_getmant(bits, imm):
        """VGETMANTPH/SH one lane.  imm8[1:0] interval ([1,2),
        [1/2,2), [1/2,1), [3/4,3/2)), imm8[3:2] sign control
        (00 src sign, 01 positive, 1x QNaN-indefinite for negative
        inputs).  Special values follow Intel Table 5-20: NaN is
        quieted, +/-0 and +/-inf map to +/-1 (sign per control,
        negative inf/negative finite with SC=1x gives the QNaN
        indefinite 0x7E00).  Caller rejects imm8[7:4] != 0."""
        if X86Min._h_is_nan(bits):
            return bits | 0x0200
        sign = bits & 0x8000
        exp = (bits >> 10) & 0x1F
        frac = bits & 0x3FF
        sc = (imm >> 2) & 3
        interv = imm & 3
        out_sign = 0 if sc & 1 else sign
        if exp == 0x1F or (exp == 0 and frac == 0):
            # inf or zero
            if sign and sc & 2 and exp == 0x1F:
                return 0x7E00
            return out_sign | 0x3C00          # +/-1.0
        if sign and sc & 2:
            return 0x7E00
        if exp == 0:
            # subnormal: normalize the fraction into [1,2) and
            # track the unbiased exponent for the [1/2,2) interval
            e = -14
            f = frac
            while not f & 0x400:
                f <<= 1
                e -= 1
            frac = f & 0x3FF
        else:
            e = exp - 15
        if interv == 0:
            out_exp = 15
        elif interv == 1:
            out_exp = 14 if e & 1 else 15
        elif interv == 2:
            out_exp = 14
        else:
            out_exp = 14 if frac & 0x200 else 15
        return out_sign | (out_exp << 10) | frac

    @staticmethod
    def _h_reduce(bits, imm):
        """VREDUCEPH/SH one lane: exact src - ROUND(2^M*src)*2^-M,
        M = imm8[7:4], rounding mode imm8[1:0] (imm8[2] selects
        MXCSR, which is RN in this interpreter) applied both to
        the integer rounding and to the final subtraction result
        rounded to binary16.  NaN is quieted; +/-inf gives +0;
        an exact zero result is -0 only under round-down."""
        from fractions import Fraction
        if X86Min._h_is_nan(bits):
            return bits | 0x0200
        exp = (bits >> 10) & 0x1F
        if exp == 0x1F:
            return 0                          # +/-inf -> +0
        mode = 0 if imm & 4 else imm & 3
        m = (imm >> 4) & 0xF
        x = Fraction(X86Min._h_to_float(bits))
        scaled = x * (1 << m)
        if mode == 0:
            r = round(scaled)
        elif mode == 1:
            r = math.floor(scaled)
        elif mode == 2:
            r = math.ceil(scaled)
        else:
            r = int(scaled)
        exact = x - Fraction(r, 1 << m)
        return X86Min._fraction_to_h_bits(
            exact, neg_zero=(mode == 1), mode=mode)

    @staticmethod
    def _h_complex_pair(a, b, c, d, acc_re, acc_im, conjugate,
                        accumulate, mode=0):
        """One complex FP16 pair (a+bi) * (c+di), or times the
        conjugate (c-di) when conjugate, optionally accumulated
        into (acc_re, acc_im).  Rounding at each FMA boundary per
        the Intel pseudocode: tmp_re/tmp_im are the first FMA
        (accumulate) or plain product a*c / b*c (multiply), then
        re = tmp_re -/+ b*d and im = tmp_im +/- a*d as FMAs."""
        if accumulate:
            tmp_re = X86Min._h_fma(a, c, acc_re, mode=mode)
            tmp_im = X86Min._h_fma(b, c, acc_im, mode=mode)
        else:
            tmp_re = X86Min._h_arith("mul", a, c, mode)
            tmp_im = X86Min._h_arith("mul", b, c, mode)
        if conjugate:
            re = X86Min._h_fma(b, d, tmp_re, mode=mode)
            im = X86Min._h_fma(a, d, tmp_im, negate_prod=True,
                               mode=mode)
        else:
            re = X86Min._h_fma(b, d, tmp_re, negate_prod=True,
                               mode=mode)
            im = X86Min._h_fma(a, d, tmp_im, mode=mode)
        return re, im

    @staticmethod
    def _aes_sbox():
        # generated, not table-copied: GF(2^8) inverse + AES affine map
        def gf_mul(a, b):
            r = 0
            while b:
                if b & 1:
                    r ^= a
                a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
                b >>= 1
            return r

        def gf_inv(a):
            if a == 0:
                return 0
            r, base, e = 1, a, 254
            while e:
                if e & 1:
                    r = gf_mul(r, base)
                base = gf_mul(base, base)
                e >>= 1
            return r
        sbox, inv = [], []
        for i in range(256):
            x = gf_inv(i)
            s = x
            for rot in (1, 2, 3, 4):
                s ^= ((x << rot) | (x >> (8 - rot))) & 0xFF
            s = (s ^ 0x63) & 0xFF
            sbox.append(s)
            inv.append(0)
        for i, s in enumerate(sbox):
            inv[s] = i
        return sbox, inv, gf_mul

    def _aes_round(self, state, key, op):
        """One 128-bit AES-NI round. op: DB imc, DC enc, DD enclast,
        DE dec, DF declast."""
        sbox, inv_sbox, gf_mul = self._aes_sbox()
        s = list(state.to_bytes(16, "little"))   # s[r+4c] = state[r][c]
        k = list(key.to_bytes(16, "little"))

        def shift_rows(inv):
            out = [0] * 16
            for r in range(4):
                for c in range(4):
                    src_c = (c - r) % 4 if inv else (c + r) % 4
                    out[r + 4 * c] = s[r + 4 * src_c]
            return out

        def mix_columns(inv):
            out = [0] * 16
            coef = (14, 11, 13, 9) if inv else (2, 3, 1, 1)
            for c in range(4):
                col = s[4 * c:4 * c + 4]
                for r in range(4):
                    v = 0
                    for i in range(4):
                        v ^= gf_mul(coef[(i - r) % 4], col[i])
                    out[r + 4 * c] = v
            return out
        if op == 0xDB:                    # aesimc
            s = mix_columns(True)
            return int.from_bytes(bytes(s), "little")
        if op in (0xDC, 0xDD):            # aesenc / aesenclast
            s = shift_rows(False)
            s = [sbox[b] for b in s]
            if op == 0xDC:
                s = mix_columns(False)
        else:                             # aesdec / aesdeclast
            s = shift_rows(True)
            s = [inv_sbox[b] for b in s]
            if op == 0xDE:
                s = mix_columns(True)
        s = [b ^ kb for b, kb in zip(s, k)]
        return int.from_bytes(bytes(s), "little")

    @staticmethod
    def _clmul64(a, b):
        r = 0
        while b:
            if b & 1:
                r ^= a
            a <<= 1
            b >>= 1
        return r & ((1 << 128) - 1)

    @staticmethod
    def _sha256_k():
        return [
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
            0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2]

    def _bmi_38(self, ctx, op):
        """BMI1/BMI2/ADX in 0F38 space.  Returns True if handled.
        VEX forms: dest = reg field, src1 = vvvv, src2 = r/m (GPR/mem),
        except blsi/blsmsk/blsr (dest = vvvv, reg field = digit) and
        sarx/shlx/shrx (count = vvvv, src = r/m) and mulx (hi = vvvv)."""
        prefix, vex = ctx["prefix"], ctx["vex"]
        is_reg, rmv = ctx["rm"]
        if op == 0xF6 and not vex and prefix in (0x66, 0xF3):
            # adcx (66, CF) / adox (F3, OF): r32/64 += r/m + carry
            size = 8 if ctx["w"] else 4
            bits = size * 8
            dst = self._get_reg(ctx["ridx"], size, ctx["rex_present"])
            src = self._get_reg(rmv, size, ctx["rex_present"]) if is_reg \
                else self._read_int(rmv, size)
            carry = self.cf if prefix == 0x66 else self.of
            total = dst + src + (1 if carry else 0)
            if prefix == 0x66:
                self.cf = total >> bits != 0
            else:
                self.of = total >> bits != 0
            self._set_reg(ctx["ridx"], total, size, ctx["rex_present"])
            return True
        if not vex or op not in (0xF2, 0xF3, 0xF5, 0xF6, 0xF7):
            return False
        size = 8 if ctx["w"] else 4
        bits = size * 8
        mask = (1 << bits) - 1
        vvvv = vex["vvvv"]

        def rm_val():
            return self._get_reg(rmv, size, ctx["rex_present"]) if is_reg \
                else self._read_int(rmv, size)

        def set_sz(result):
            self.zf = (result & mask) == 0
            self.sf = bool((result >> (bits - 1)) & 1)

        if op == 0xF2 and prefix == 0:            # andn dest, src1, src2
            result = (~self._get_reg(vvvv, size, True) & mask) & rm_val()
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            set_sz(result)
            self.cf = self.of = False
            return True
        if op == 0xF3 and prefix == 0:            # blsi/blsmsk/blsr
            digit = ctx["ridx"] & 7
            src = rm_val()
            if digit == 3:                        # blsi: src & -src
                result = src & (-src & mask)
                self.cf = src != 0
            elif digit == 2:                      # blsmsk: src ^ (src-1)
                result = (src ^ ((src - 1) & mask)) & mask
                self.cf = src == 0
            elif digit == 1:                      # blsr: src & (src-1)
                result = src & ((src - 1) & mask)
                self.cf = src == 0
            else:
                return False
            self._set_reg(vvvv, result, size, True)
            set_sz(result)
            self.of = False
            return True
        if op == 0xF5 and prefix == 0:            # bzhi dest, src, index
            src = rm_val()
            index = self._get_reg(vvvv, size, True) & 0xFF
            result = src if index >= bits else src & ((1 << index) - 1)
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            set_sz(result)
            self.cf = index >= bits
            self.of = False
            return True
        if op == 0xF5 and prefix in (0xF2, 0xF3):  # pdep (F2) / pext (F3)
            src = self._get_reg(vvvv, size, True)
            ctrl = rm_val()
            result = 0
            if prefix == 0xF2:                    # deposit low bits of src
                bit = 0
                for i in range(bits):
                    if (ctrl >> i) & 1:
                        if (src >> bit) & 1:
                            result |= 1 << i
                        bit += 1
            else:                                 # extract bits of src
                bit = 0
                for i in range(bits):
                    if (ctrl >> i) & 1:
                        if (src >> i) & 1:
                            result |= 1 << bit
                        bit += 1
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            return True
        if op == 0xF6 and prefix == 0xF2:         # mulx hi, lo, src (rdx)
            src = rm_val()
            prod = (self.reg["rdx"] & mask) * src
            self._set_reg(vvvv, prod & mask, size, True)
            self._set_reg(ctx["ridx"], (prod >> bits) & mask, size,
                          ctx["rex_present"])
            return True
        if op == 0xF7 and prefix == 0:            # bextr dest, src, control
            src = rm_val()
            ctrl = self._get_reg(vvvv, size, True)
            start, length = ctrl & 0xFF, (ctrl >> 8) & 0xFF
            if start >= bits:
                result = 0
            else:
                result = (src >> start) & \
                    (mask if length >= bits else (1 << length) - 1)
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            set_sz(result)
            self.cf = self.of = False
            return True
        if op == 0xF7 and prefix in (0x66, 0xF2, 0xF3):
            # shlx (66) / shrx (F2) / sarx (F3): dest, src=r/m, count=vvvv
            src = rm_val()
            count = self._get_reg(vvvv, size, True) & (bits - 1)
            if prefix == 0x66:
                result = (src << count) & mask
            elif prefix == 0xF2:
                result = src >> count
            else:
                result = (_sext(src, bits) >> count) & mask
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            return True
        return False

    def _sha_38(self, ctx, op):
        """SHA-NI 0F38 C8-CD.  Lane order: xmm dwords [3..0] as stored."""
        def dwords(v):
            return self._lanes(v, 128, 32)

        def pack(vals):
            return self._pack_lanes([v & 0xFFFFFFFF for v in vals], 32, 128)

        def rotr(x, n):
            return ((x >> n) | (x << (32 - n))) & 0xFFFFFFFF

        def rotl(x, n):
            return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF
        a = dwords(self._ymm[ctx["ridx"]] & ((1 << 128) - 1))
        b = dwords(self._sse_src(ctx, 128))
        if op == 0xC8:                            # sha1nexte
            out = [b[0], b[1], b[2],
                   (rotl(a[3], 30) + b[3]) & 0xFFFFFFFF]
            self._sse_set_dest(ctx, pack(out), 128)
            return True
        if op == 0xC9:                            # sha1msg1
            out = [a[0] ^ b[2], a[1] ^ b[3], a[2] ^ a[0], a[3] ^ a[1]]
            self._sse_set_dest(ctx, pack(out), 128)
            return True
        if op == 0xCA:                            # sha1msg2
            out = [0, 0, 0, 0]
            out[3] = rotl(a[3] ^ b[2], 1)
            out[2] = rotl(a[2] ^ b[1], 1)
            out[1] = rotl(a[1] ^ b[0], 1)
            out[0] = rotl(a[0] ^ out[3], 1)
            self._sse_set_dest(ctx, pack(out), 128)
            return True
        if op == 0xCB:                            # sha256rnds2
            # SRC1 (dest) holds C,D,G,H in dwords 3,2,1,0; SRC2 holds
            # A,B,E,F in dwords 3,2,1,0; xmm0 holds W+K for the two
            # rounds in dwords 0,1.  DEST gets updated A,B,E,F.
            C, D, G, H = a[3], a[2], a[1], a[0]
            A, B, E, F = b[3], b[2], b[1], b[0]
            wk = dwords(self._ymm[0] & ((1 << 128) - 1))
            for rnd in range(2):
                s1 = rotr(E, 6) ^ rotr(E, 11) ^ rotr(E, 25)
                ch = (E & F) ^ (~E & G)
                t1 = (H + s1 + ch + wk[rnd]) & 0xFFFFFFFF
                s0 = rotr(A, 2) ^ rotr(A, 13) ^ rotr(A, 22)
                maj = (A & B) ^ (A & C) ^ (B & C)
                t2 = (s0 + maj) & 0xFFFFFFFF
                H, G, F, E = G, F, E, (D + t1) & 0xFFFFFFFF
                D, C, B, A = C, B, A, (t1 + t2) & 0xFFFFFFFF
            self._sse_set_dest(ctx, pack([F, E, B, A]), 128)
            return True
        if op == 0xCC:                            # sha256msg1
            def s0(x):
                return rotr(x, 7) ^ rotr(x, 18) ^ (x >> 3)
            out = [(a[0] + s0(a[1])) & 0xFFFFFFFF,
                   (a[1] + s0(a[2])) & 0xFFFFFFFF,
                   (a[2] + s0(a[3])) & 0xFFFFFFFF,
                   (a[3] + s0(b[0])) & 0xFFFFFFFF]
            self._sse_set_dest(ctx, pack(out), 128)
            return True
        if op == 0xCD:                            # sha256msg2
            def s1(x):
                return rotr(x, 17) ^ rotr(x, 19) ^ (x >> 10)
            out = [0, 0, 0, 0]
            out[0] = (a[0] + s1(b[2])) & 0xFFFFFFFF
            out[1] = (a[1] + s1(b[3])) & 0xFFFFFFFF
            out[2] = (a[2] + s1(out[0])) & 0xFFFFFFFF
            out[3] = (a[3] + s1(out[1])) & 0xFFFFFFFF
            self._sse_set_dest(ctx, pack(out), 128)
            return True
        return False

    # SM4 S-box (GB/T 32907-2016 table).
    _SM4_SBOX = bytes((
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
        0x79, 0xee, 0x5f, 0x3e, 0xd7, 0xcb, 0x39, 0x48))

    def _sm4_exec(self, key_sched, src1, src2, width):
        """vsm4rnds4/vsm4key4 core: independent 128-bit lanes,
        four rounds each.  src1 dwords are the state (rnds) or
        K[i..i+3] (key), src2 dwords the round keys / CK words,
        lowest dword first; the four produced words replace the
        lane in production order.  The dest register is not an
        input."""
        sbox = self._SM4_SBOX

        def rol(x, n):
            return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF

        def t(word):
            sub = 0
            for i in range(4):
                sub |= sbox[(word >> (8 * i)) & 0xFF] << (8 * i)
            if key_sched:                 # L': rol 13, 23
                return sub ^ rol(sub, 13) ^ rol(sub, 23)
            # L: rol 2, 10, 18, 24
            return (sub ^ rol(sub, 2) ^ rol(sub, 10)
                    ^ rol(sub, 18) ^ rol(sub, 24))

        a = self._lanes(src1, width, 32)
        b = self._lanes(src2, width, 32)
        out = []
        for base in range(0, width // 32, 4):
            x0, x1, x2, x3 = a[base:base + 4]
            for j in range(4):
                x4 = x0 ^ t(x1 ^ x2 ^ x3 ^ b[base + j])
                out.append(x4)
                x0, x1, x2, x3 = x1, x2, x3, x4
        return self._pack_lanes(out, 32, width)

    def _crypto_38(self, ctx, op):
        """SHA512 / SM3-msg / SM4 VEX forms in 0F38 space.

        SHA512: VEX.256.F2.W0 CB/CC/CD, register-only; dest is
        read (CDGH / partial schedule), src1 is vvvv (rnds2
        ABEF), src2 is r/m (rnds2 WK xmm, msg1 xmm q0, msg2
        ymm q2/q3); msg1/msg2 encode the vvvv field as 1111
        (decoded register 0 in this model's vex dict).
        SM3: VEX.128.W0 DA, NP=msg1 / 66=msg2; dest is read,
        src1 vvvv, src2 r/m128.
        SM4: VEX.W0 DA, F2=rnds4 / F3=key4, L=0/1; dest is
        write-only, src1 vvvv, src2 r/m at the vector width.
        Returns False for any other prefix/W/L/mod shape."""
        prefix, width, vex = ctx["prefix"], ctx["width"], ctx["vex"]
        is_reg, rmv = ctx["rm"]
        if not vex or ctx["w"]:
            return False

        def rol32(x, n):
            return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF

        if prefix == 0xF2 and op in (0xCB, 0xCC, 0xCD):
            # ---- SHA512 (VEX.256 only, mod=3 only)
            if width != 256 or not is_reg:
                return False
            dest = self._lanes(
                self._ymm[ctx["ridx"]] & ((1 << 256) - 1), 256, 64)

            def rotr64(x, n):
                return ((x >> n) | (x << (64 - n))) & MASK64

            if op == 0xCB:                # vsha512rnds2
                src1 = self._lanes(self._sse_a(ctx, 256), 256, 64)
                wk = self._lanes(self._ymm[rmv] & ((1 << 128) - 1),
                                 128, 64)
                C, D, G, H = dest[3], dest[2], dest[1], dest[0]
                A, B, E, F = src1[3], src1[2], src1[1], src1[0]
                for rnd in range(2):
                    s1 = rotr64(E, 14) ^ rotr64(E, 18) \
                        ^ rotr64(E, 41)
                    ch = (E & F) ^ (~E & G & MASK64)
                    t1 = (H + s1 + ch + wk[rnd]) & MASK64
                    s0 = rotr64(A, 28) ^ rotr64(A, 34) \
                        ^ rotr64(A, 39)
                    maj = (A & B) ^ (A & C) ^ (B & C)
                    t2 = (s0 + maj) & MASK64
                    H, G, F, E = G, F, E, (D + t1) & MASK64
                    D, C, B, A = C, B, A, (t1 + t2) & MASK64
                out = [F, E, B, A]
            elif vex["vvvv"] != 0:
                return False              # vvvv field reserved 1111
            elif op == 0xCC:              # vsha512msg1
                def s0(x):
                    return rotr64(x, 1) ^ rotr64(x, 8) ^ (x >> 7)
                nxt = self._ymm[rmv] & MASK64   # src2 qword 0
                out = [(dest[i] + s0(dest[i + 1] if i < 3 else nxt))
                       & MASK64 for i in range(4)]
            else:                         # vsha512msg2
                def s1(x):
                    return rotr64(x, 19) ^ rotr64(x, 61) ^ (x >> 6)
                src2 = self._lanes(
                    self._ymm[rmv] & ((1 << 256) - 1), 256, 64)
                out = [0, 0, 0, 0]
                u, v = src2[2], src2[3]
                for i in range(4):
                    out[i] = (dest[i] + s1(u)) & MASK64
                    u, v = v, out[i]
            self._sse_set_dest(
                ctx, self._pack_lanes(out, 64, 256), 256)
            return True
        if op == 0xDA and prefix in (0, 0x66):
            # ---- SM3 message expansion (VEX.128 only)
            if width != 128:
                return False
            dest = self._lanes(
                self._ymm[ctx["ridx"]] & ((1 << 128) - 1), 128, 32)
            src1 = self._lanes(self._sse_a(ctx, 128), 128, 32)
            src2 = self._lanes(self._sse_src(ctx, 128), 128, 32)

            def p1(x):
                return x ^ rol32(x, 15) ^ rol32(x, 23)
            if prefix == 0:               # vsm3msg1
                out = []
                for i in range(4):
                    x = dest[i] ^ src2[i]
                    if i < 3:
                        x ^= rol32(src1[i], 15)
                    out.append(p1(x))
            else:                         # vsm3msg2
                out = []
                w = 0
                for i in range(4):
                    x = dest[i] ^ src2[i] ^ rol32(src1[i], 7)
                    if i == 0:
                        w = x
                    elif i == 3:
                        x ^= p1(rol32(w, 15))
                    out.append(x)
            self._sse_set_dest(
                ctx, self._pack_lanes(out, 32, 128), 128)
            return True
        if op == 0xDA and prefix in (0xF2, 0xF3):
            # ---- SM4 (VEX 128/256)
            result = self._sm4_exec(prefix == 0xF3,
                                    self._sse_a(ctx),
                                    self._sse_src(ctx), width)
            self._sse_set_dest(ctx, result, width)
            return True
        return False

    def _sse_38(self, ctx, op):
        prefix, width, vex = ctx["prefix"], ctx["width"], ctx["vex"]
        is_reg, rmv = ctx["rm"]
        # ---- BMI1/BMI2/ADX (VEX-encoded GPR ops, plus legacy adcx/adox)
        if self._bmi_38(ctx, op):
            return True
        # ---- FMA (VEX 66 0F38 96-9F/A6-AF/B6-BF)
        if vex and prefix == 0x66 and 0x96 <= op <= 0xBF \
                and (op & 0x0F) >= 0x6:
            pd = bool(ctx["w"])
            scalar = (op & 0x0F) in (0x9, 0xB, 0xD, 0xF)
            dest = self._fp_unpack(
                self._ymm[ctx["ridx"]] & ((1 << width) - 1), width, pd)
            s1 = self._fp_unpack(self._sse_a(ctx), width, pd)
            s2 = self._fp_unpack(self._sse_src(ctx), width, pd)
            out = self._fma_exec(op, dest, s1, s2, pd, scalar)
            if out is None:
                return False
            result = self._fp_pack(out, width, pd)
            if scalar:
                lane = 64 if pd else 32
                self._sse_scalar_result(ctx, result & ((1 << lane) - 1), pd)
            else:
                self._sse_set_dest(ctx, result)
            return True
        # ---- AES-NI / VAES (66 0F38 DB-DF)
        if prefix == 0x66 and op in (0xDB, 0xDC, 0xDD, 0xDE, 0xDF):
            if vex:
                a, b = self._sse_a(ctx), self._sse_src(ctx)
                out = 0
                for base in range(0, width, 128):
                    st = (a >> base) & ((1 << 128) - 1)
                    ky = (b >> base) & ((1 << 128) - 1)
                    out |= self._aes_round(st, ky, op) << base
                self._sse_set_dest(ctx, out)
            else:
                st = self._ymm[ctx["ridx"]] & ((1 << 128) - 1)
                ky = self._sse_src(ctx, 128)
                self._sse_set_dest(ctx, self._aes_round(st, ky, op), 128)
            return True
        # ---- GFNI gf2p8mulb (66 0F38 CF, legacy + VEX)
        if prefix == 0x66 and op == 0xCF:
            wdt = width if vex else 128
            result = self._gfni_exec(
                "mul", self._sse_a(ctx, wdt), self._sse_src(ctx, wdt),
                wdt)
            self._sse_set_dest(ctx, result, wdt)
            return True
        # ---- SHA-NI (0F38 C8-CD, no prefix, xmm only)
        if prefix == 0 and not vex and 0xC8 <= op <= 0xCD:
            return self._sha_38(ctx, op)
        # ---- SHA512 / SM3-msg / SM4 (VEX 0F38 CB-CD F2, DA)
        if vex and self._crypto_38(ctx, op):
            return True
        if prefix in (0xF2, 0xF3) and op not in (0xF0, 0xF1):
            return False
        w = width if (prefix == 0x66 or vex) else 64
        a = self._sse_a(ctx, w)
        b = self._sse_src(ctx, w)

        def sat(v, lane, signed=True):
            if signed:
                return max(-(1 << (lane - 1)), min((1 << (lane - 1)) - 1, v))
            return max(0, min((1 << lane) - 1, v))

        def lane_op(lane, fn, signed=False):
            av = self._lanes(a, w, lane, signed)
            bv = self._lanes(b, w, lane, signed)
            return self._pack_lanes([fn(x, y) for x, y in zip(av, bv)],
                                    lane, w)

        if op == 0x00:                        # pshufb
            out = []
            for base in range(0, w, 128):
                av = self._lanes((a >> base) & ((1 << 128) - 1), 128, 8)
                bv = self._lanes((b >> base) & ((1 << 128) - 1), 128, 8)
                out += [0 if idx & 0x80 else av[idx & 0x0F] for idx in bv]
            self._sse_set_dest(ctx, self._pack_lanes(out, 8, w), w)
            return True
        if op in (0x01, 0x02, 0x03, 0x05, 0x06, 0x07):   # phadd/phsub
            lane = 32 if op in (0x02, 0x06) else 16
            sgn = -1 if op in (0x05, 0x06, 0x07) else 1
            out = []
            for val in (a, b):
                vals = self._lanes(val, w, lane, signed=True)
                for i in range(0, len(vals), 2):
                    r = vals[i] + sgn * vals[i + 1]
                    out.append(sat(r, lane) if op in (0x03, 0x07) else r)
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, w), w)
            return True
        if op == 0x04:                        # pmaddubsw
            av = self._lanes(a, w, 8)
            bv = self._lanes(b, w, 8, signed=True)
            out = [sat(av[i] * bv[i] + av[i + 1] * bv[i + 1], 16)
                   for i in range(0, len(av), 2)]
            self._sse_set_dest(ctx, self._pack_lanes(out, 16, w), w)
            return True
        if op in (0x08, 0x09, 0x0A):          # psign b/w/d
            lane = {0x08: 8, 0x09: 16, 0x0A: 32}[op]
            result = lane_op(lane, lambda x, y: 0 if y == 0 else
                             (x if y > 0 else -x), signed=True)
            self._sse_set_dest(ctx, result, w)
            return True
        if op == 0x0B:                        # pmulhrsw
            result = lane_op(16, lambda x, y: sat(((x * y) + 0x4000) >> 15,
                                                  16), signed=True)
            self._sse_set_dest(ctx, result, w)
            return True
        if op in (0x0C, 0x0D):                # vpermilps/pd (reg control)
            if not vex:
                return False
            if op == 0x0C:
                av = self._lanes(a, width, 32)
                bv = self._lanes(b, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [av[base + (bv[base + i] & 3)] for i in range(4)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 32, width))
            else:
                av = self._lanes(a, width, 64)
                bv = self._lanes(b, width, 64)
                out = []
                for half in range(width // 128):
                    base = half * 2
                    out += [av[base + ((bv[base + i] >> 1) & 1)]
                            for i in range(2)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 64, width))
            return True
        if op in (0x10, 0x14, 0x15):          # pblendvb/blendvps/blendvpd
            mask = self._ymm[0] & ((1 << w) - 1)
            lane = {0x10: 8, 0x14: 32, 0x15: 64}[op]
            av = self._lanes(a, w, lane)
            bv = self._lanes(b, w, lane)
            mv = self._lanes(mask, w, lane)
            out = [y if (m >> (lane - 1)) & 1 else x
                   for x, y, m in zip(av, bv, mv)]
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, w), w)
            return True
        if op == 0x13:                        # vcvtph2ps
            if not vex:
                return False
            src_w = 128 if width == 256 else 64
            halves = self._lanes(self._sse_src(ctx, src_w), src_w, 16)
            vals = [struct.unpack("<e", h.to_bytes(2, "little"))[0]
                    for h in halves]
            self._sse_set_dest(ctx, self._fp_pack(vals, width, False))
            return True
        if op == 0x17:                        # ptest (vvvv unused in VEX)
            a = self._ymm[ctx["ridx"]] & ((1 << w) - 1)
            self.zf = (a & b) == 0
            self.cf = (~a & b) == 0
            self.of = self.sf = self.pf = self.af = False
            return True
        if op in (0x18, 0x19, 0x1A, 0x58, 0x59, 0x78, 0x79):
            if not vex and op in (0x18, 0x19, 0x1A):
                return False
            if op in (0x18, 0x58):            # broadcastss / vpbroadcastd
                v = self._sse_src(ctx, 32)
                self._sse_set_dest(
                    ctx, self._pack_lanes([v] * (width // 32), 32, width))
            elif op in (0x19, 0x59):          # broadcastsd / vpbroadcastq
                v = self._sse_src(ctx, 64)
                self._sse_set_dest(
                    ctx, self._pack_lanes([v] * (width // 64), 64, width))
            elif op == 0x1A:                  # vbroadcastf128
                v = self._sse_src(ctx, 128)
                self._sse_set_dest(ctx, v | (v << 128), 256)
            elif op == 0x78:                  # vpbroadcastb
                v = self._get_reg(rmv, 4, ctx["rex_present"]) & 0xFF \
                    if is_reg else self._read_int(rmv, 1)
                self._sse_set_dest(
                    ctx, self._pack_lanes([v] * (width // 8), 8, width))
            else:                             # vpbroadcastw
                v = self._get_reg(rmv, 4, ctx["rex_present"]) & 0xFFFF \
                    if is_reg else self._read_int(rmv, 2)
                self._sse_set_dest(
                    ctx, self._pack_lanes([v] * (width // 16), 16, width))
            return True
        if op in (0x1C, 0x1D, 0x1E):          # pabs b/w/d
            lane = {0x1C: 8, 0x1D: 16, 0x1E: 32}[op]
            vals = self._lanes(b, w, lane, signed=True)
            out = [abs(v) if v != -(1 << (lane - 1)) else (1 << (lane - 1))
                   for v in vals]
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, w), w)
            return True
        if 0x20 <= op <= 0x25 or 0x30 <= op <= 0x35:   # pmovsx / pmovzx
            signed = op < 0x30
            kind = op & 0x0F
            src_lane, dst_lane = ((8, 16), (8, 32), (8, 64),
                                  (16, 32), (16, 64), (32, 64))[kind]
            count = width // dst_lane
            src_w = count * src_lane
            vals = self._lanes(self._sse_src(ctx, src_w), src_w, src_lane,
                               signed=signed)
            self._sse_set_dest(ctx, self._pack_lanes(vals, dst_lane, width))
            return True
        if op == 0x28:                        # pmuldq
            av = self._lanes(a, w, 32, signed=True)
            bv = self._lanes(b, w, 32, signed=True)
            out = [av[i] * bv[i] for i in range(0, len(av), 2)]
            self._sse_set_dest(ctx, self._pack_lanes(out, 64, w), w)
            return True
        if op == 0x29:                        # pcmpeqq
            self._sse_set_dest(ctx, lane_op(
                64, lambda x, y: MASK64 if x == y else 0), w)
            return True
        if op == 0x2A:                        # movntdqa (load)
            self._sse_set_dest(ctx, self._sse_src(ctx, w), w)
            return True
        if op == 0x2B:                        # packusdw
            out = []
            chunk = 128 if w >= 128 else 64
            for base in range(0, w, chunk):
                for val in (a, b):
                    part = (val >> base) & ((1 << chunk) - 1)
                    lanes = self._lanes(part, chunk, 32, signed=True)
                    out += [sat(v, 16, signed=False) for v in lanes]
            self._sse_set_dest(ctx, self._pack_lanes(out, 16, w), w)
            return True
        if op in (0x2C, 0x2D, 0x2E, 0x2F, 0x8C, 0x8E):
            # vmaskmovps/pd, vpmaskmovd/q (load 2C/2D/8C, store 2E/2F/8E)
            if not vex or is_reg:
                return False
            lane = 64 if op in (0x2D, 0x2F) or (op in (0x8C, 0x8E)
                                                 and ctx["w"]) else 32
            mask = self._sse_a(ctx)
            mv = self._lanes(mask, width, lane)
            if op in (0x2C, 0x2D, 0x8C):
                out = []
                for i, m in enumerate(mv):
                    out.append(self._read_int(rmv + i * (lane // 8),
                                              lane // 8)
                               if (m >> (lane - 1)) & 1 else 0)
                self._sse_set_dest(ctx, self._pack_lanes(out, lane, width))
            else:
                data = self._ymm[ctx["ridx"]]
                dv = self._lanes(data, width, lane)
                for i, m in enumerate(mv):
                    if (m >> (lane - 1)) & 1:
                        self._write_int(rmv + i * (lane // 8), dv[i],
                                        lane // 8)
            return True
        if op in (0x16, 0x36):                # vpermps / vpermd
            if not vex or width != 256:
                return False
            av = self._lanes(a, 256, 32)      # index in src1 (vvvv)
            bv = self._lanes(b, 256, 32)
            out = [bv[idx & 7] for idx in av]
            self._sse_set_dest(ctx, self._pack_lanes(out, 32, 256), 256)
            return True
        if op == 0x37:                        # pcmpgtq
            self._sse_set_dest(ctx, lane_op(
                64, lambda x, y: MASK64 if x > y else 0, signed=True), w)
            return True
        minmax = {0x38: (8, min, True), 0x39: (32, min, True),
                  0x3A: (16, min, False), 0x3B: (32, min, False),
                  0x3C: (8, max, True), 0x3D: (32, max, True),
                  0x3E: (16, max, False), 0x3F: (32, max, False)}
        if op in minmax:
            lane, fn, signed = minmax[op]
            self._sse_set_dest(ctx, lane_op(lane, fn, signed), w)
            return True
        if op == 0x40:                        # pmulld
            self._sse_set_dest(ctx, lane_op(
                32, lambda x, y: (x * y) & 0xFFFFFFFF, signed=True), w)
            return True
        if op == 0x41:                        # phminposuw
            vals = self._lanes(b, 128, 16)
            idx = min(range(8), key=lambda i: vals[i])
            self._sse_set_dest(ctx, vals[idx] | (idx << 16), 128)
            return True
        if op in (0x45, 0x46, 0x47):          # vpsrlvd/vpsravd/vpsllvd
            if not vex:
                return False
            lane = 64 if ctx["w"] else 32
            av = self._lanes(a, width, lane, signed=(op == 0x46))
            bv = self._lanes(b, width, lane)
            out = []
            for v, count in zip(av, bv):
                if op == 0x45:
                    out.append(0 if count >= lane else
                               (v & ((1 << lane) - 1)) >> count)
                elif op == 0x46:
                    out.append(v >> min(count, lane - 1))
                else:
                    out.append(0 if count >= lane else v << count)
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, width))
            return True
        return False

    def _sse_3a(self, ctx, op):
        # AVX2 integer aliases of the FP lane-crossing ops
        op = {0x38: 0x18, 0x39: 0x19, 0x46: 0x06}.get(op, op)
        prefix, width, vex = ctx["prefix"], ctx["width"], ctx["vex"]
        is_reg, rmv = ctx["rm"]
        if op == 0xDE and prefix == 0x66 and vex:
            # vsm3rnds2 xmm1, xmm2, xmm3/m128, imm8 (VEX.128.W0):
            # dest holds C,D,G,H in dwords 3,2,1,0 (unrotated;
            # the instruction pre-rotates C/D by 9 and G/H by
            # 19), src1 A,B,E,F likewise, src2 W[j],W[j+1] in
            # dwords 0,1 and W[j+4],W[j+5] in dwords 2,3.
            # imm8 & 0x3E is the even round number j.
            if width != 128 or ctx["w"]:
                return False
            imm = self._fetch1() & 0x3E
            dest = self._lanes(
                self._ymm[ctx["ridx"]] & ((1 << 128) - 1), 128, 32)
            src1 = self._lanes(self._sse_a(ctx, 128), 128, 32)
            src2 = self._lanes(self._sse_src(ctx, 128), 128, 32)

            def rol32(x, n):
                n &= 31
                return ((x << n) | (x >> ((32 - n) & 31))) \
                    & 0xFFFFFFFF

            def p0(x):
                return x ^ rol32(x, 9) ^ rol32(x, 17)
            A, B, E, F = src1[3], src1[2], src1[1], src1[0]
            C = rol32(dest[3], 9)
            D = rol32(dest[2], 9)
            G = rol32(dest[1], 19)
            H = rol32(dest[0], 19)
            const = 0x79CC4519 if imm < 16 else 0x7A879D8A
            const = rol32(const, imm) if imm else const
            for i in range(2):
                s = rol32(A, 12)
                ss1 = rol32((s + E + const) & 0xFFFFFFFF, 7)
                ss2 = ss1 ^ s
                if imm < 16:
                    ff = A ^ B ^ C
                    gg = E ^ F ^ G
                else:
                    ff = (A & B) | (A & C) | (B & C)
                    gg = (E & F) | (~E & G & 0xFFFFFFFF)
                w = src2[i]
                t1 = (ff + D + ss2 + (w ^ src2[i + 2])) \
                    & 0xFFFFFFFF
                t2 = (gg + H + ss1 + w) & 0xFFFFFFFF
                D, C, B, A = C, rol32(B, 9), A, t1
                H, G, F, E = G, rol32(F, 19), E, p0(t2)
                const = rol32(const, 1)
            self._sse_set_dest(
                ctx, self._pack_lanes([F, E, B, A], 32, 128), 128)
            return True
        a = self._sse_a(ctx)
        b = self._sse_src(ctx)

        if op in (0xCE, 0xCF) and prefix == 0x66:
            imm = self._fetch1()              # gf2p8affine(invb)qb
            wdt = width if vex else 128
            result = self._gfni_exec(
                "affine" if op == 0xCE else "affineinv", a, b, wdt, imm)
            self._sse_set_dest(ctx, result, wdt)
            return True
        if op == 0x44 and prefix == 0x66:     # pclmulqdq / vpclmulqdq
            imm = self._fetch1()
            out = 0
            for base in range(0, width, 128):
                av = (a >> base) & ((1 << 128) - 1) if vex else \
                    self._ymm[ctx["ridx"]] & ((1 << 128) - 1)
                bv = (b >> base) & ((1 << 128) - 1)
                x = (av >> 64) & MASK64 if imm & 0x01 else av & MASK64
                y = (bv >> 64) & MASK64 if imm & 0x10 else bv & MASK64
                out |= self._clmul64(x, y) << base
            self._sse_set_dest(ctx, out, width if vex else 128)
            return True
        if op == 0xDF and prefix == 0x66 and not vex:
            imm = self._fetch1()              # aeskeygenassist
            sbox, _inv, _mul = self._aes_sbox()
            src = self._sse_src(ctx, 128)

            def sub_word(w):
                return int.from_bytes(bytes(sbox[c] for c in
                                            w.to_bytes(4, "little")),
                                      "little")

            def rot_word(w):
                return ((w >> 8) | (w << 24)) & 0xFFFFFFFF
            # Intel: DEST[31:0]=SubWord(SRC[63:32]),
            # DEST[63:32]=RotWord(DEST[31:0])^RCON,
            # DEST[95:64]=SubWord(SRC[127:96]),
            # DEST[127:96]=RotWord(DEST[95:64])^RCON
            lo = sub_word((src >> 32) & 0xFFFFFFFF)
            hi = sub_word((src >> 96) & 0xFFFFFFFF)
            result = lo | ((rot_word(lo) ^ imm) << 32) | (hi << 64) \
                | ((rot_word(hi) ^ imm) << 96)
            self._sse_set_dest(ctx, result, 128)
            return True
        if op == 0xCC and prefix == 0 and not vex:
            imm = self._fetch1() & 3          # sha1rnds4
            def dwords(v):
                return self._lanes(v, 128, 32)

            def rotl(x, n):
                return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF
            st = dwords(self._ymm[ctx["ridx"]] & ((1 << 128) - 1))
            msg = dwords(b)
            # state A,B,C,D in dwords 3,2,1,0; E from msg dword3
            A, B, C, D = st[3], st[2], st[1], st[0]
            E = msg[3]
            consts = (0x5A827999, 0x6ED9EBA1, 0x8F1BBCDC, 0xCA62C1D6)
            for rnd in range(4):
                if imm == 0:
                    f = (B & C) | (~B & D)
                elif imm == 2:
                    f = (B & C) | (B & D) | (C & D)
                else:
                    f = B ^ C ^ D
                w = msg[3 - rnd]
                total = (rotl(A, 5) + f + E + consts[imm] + w) \
                    & 0xFFFFFFFF
                E, D, C, B, A = D, C, rotl(B, 30), A, total
            # result A,B,C,D in dwords 3,2,1,0 (E discarded; the
            # caller recovers it with sha1nexte)
            result = self._pack_lanes([D, C, B, A], 32, 128)
            self._sse_set_dest(ctx, result, 128)
            return True
        if op == 0xF0 and vex and prefix == 0xF2:
            imm = self._fetch1()              # rorx dest, src, imm8
            size = 8 if ctx["w"] else 4
            bits = size * 8
            src = self._get_reg(rmv, size, ctx["rex_present"]) if is_reg \
                else self._read_int(rmv, size)
            count = imm & (bits - 1)
            result = ((src >> count) | (src << ((bits - count) % bits))) \
                & ((1 << bits) - 1) if count else src
            self._set_reg(ctx["ridx"], result, size, ctx["rex_present"])
            return True
        if op in (0x00, 0x01):                # vpermq/vpermpd imm8
            imm = self._fetch1()
            if not vex or width != 256:
                return False
            lanes = self._lanes(b, 256, 64)
            out = [lanes[(imm >> (i * 2)) & 3] for i in range(4)]
            self._sse_set_dest(ctx, self._pack_lanes(out, 64, 256), 256)
            return True
        if op in (0x04, 0x05):                # vpermilps/pd imm8
            imm = self._fetch1()
            if not vex:
                return False
            if op == 0x04:
                av = self._lanes(a, width, 32) if False else \
                    self._lanes(b, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [av[base + ((imm >> (i * 2)) & 3)]
                            for i in range(4)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 32, width))
            else:
                av = self._lanes(b, width, 64)
                out = []
                for half in range(width // 128):
                    base = half * 2
                    out += [av[base + ((imm >> (i * 2)) & 1)]
                            for i in range(2)]
                self._sse_set_dest(ctx, self._pack_lanes(out, 64, width))
            return True
        if op == 0x06:                        # vperm2f128 imm8
            imm = self._fetch1()
            if not vex or width != 256:
                return False
            halves = [(a & ((1 << 128) - 1)), (a >> 128) & ((1 << 128) - 1),
                      (b & ((1 << 128) - 1)), (b >> 128) & ((1 << 128) - 1)]
            lo = 0 if imm & 0x08 else halves[imm & 3]
            hi = 0 if imm & 0x80 else halves[(imm >> 4) & 3]
            self._sse_set_dest(ctx, lo | (hi << 128), 256)
            return True
        if op in (0x08, 0x09, 0x0A, 0x0B):    # roundps/pd/ss/sd
            imm = self._fetch1()
            mode = imm & 3
            if imm & 4:
                mode = 0                      # MXCSR: nearest (only mode)
            pd = op in (0x09, 0x0B)
            scalar = op in (0x0A, 0x0B)

            def rnd(x):
                if math.isnan(x) or math.isinf(x):
                    return x
                if mode == 0:
                    r = float(round(x))
                elif mode == 1:
                    r = float(math.floor(x))
                elif mode == 2:
                    r = float(math.ceil(x))
                else:
                    r = float(math.trunc(x))
                return math.copysign(r, x) if r == 0 else r

            vals = self._fp_unpack(b, width, pd)
            result = self._fp_pack([rnd(v) for v in vals], width, pd)
            if scalar:
                lane = 64 if pd else 32
                self._sse_scalar_result(ctx, result & ((1 << lane) - 1), pd)
            else:
                self._sse_set_dest(ctx, result)
            return True
        if op in (0x02, 0x0C, 0x0D, 0x0E):    # vpblendd/blendps/pd/pblendw
            imm = self._fetch1()
            lane = {0x02: 32, 0x0C: 32, 0x0D: 64, 0x0E: 16}[op]
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            out = []
            for i, (x, y) in enumerate(zip(av, bv)):
                bit = i % (128 // lane) if lane == 16 else i
                out.append(y if (imm >> bit) & 1 else x)
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, width))
            return True
        if op == 0x0F:                        # palignr
            imm = self._fetch1()
            w = width if (prefix == 0x66 or vex) else 64
            av = self._sse_a(ctx, w)
            bv = self._sse_src(ctx, w)
            out = 0
            chunk = 128 if w >= 128 else 64
            for base in range(0, w, chunk):
                hi = (av >> base) & ((1 << chunk) - 1)
                lo = (bv >> base) & ((1 << chunk) - 1)
                concat = (hi << chunk) | lo
                piece = 0 if imm * 8 >= chunk * 2 else \
                    (concat >> (imm * 8)) & ((1 << chunk) - 1)
                out |= piece << base
            self._sse_set_dest(ctx, out, w)
            return True
        if op in (0x14, 0x15, 0x16, 0x17):    # pextrb/w/d/q, extractps
            imm = self._fetch1()
            src = self._ymm[ctx["ridx"]]
            if op == 0x14:
                val, size = (src >> ((imm & 15) * 8)) & 0xFF, 1
            elif op == 0x15:
                val, size = (src >> ((imm & 7) * 16)) & 0xFFFF, 2
            elif op == 0x17:
                val, size = (src >> ((imm & 3) * 32)) & 0xFFFFFFFF, 4
            else:
                size = 8 if ctx["w"] else 4
                val = (src >> ((imm & (1 if size == 8 else 3)) * size * 8)) \
                    & ((1 << (size * 8)) - 1)
            if is_reg:
                # register destination is written as r32/r64 (zero-extended)
                self._set_reg(rmv, val, 8 if (op == 0x16 and ctx["w"]) else 4,
                              ctx["rex_present"])
            else:
                self._write_int(rmv, val, size)
            return True
        if op in (0x18, 0x19):                # vinsertf128 / vextractf128
            imm = self._fetch1() & 1
            if not vex:
                return False
            if op == 0x18:
                src128 = self._sse_src(ctx, 128)
                base = a & ((1 << 256) - 1)
                if imm:
                    result = (base & ((1 << 128) - 1)) | (src128 << 128)
                else:
                    result = (base & ~((1 << 128) - 1)) | src128
                self._sse_set_dest(ctx, result, 256)
            else:
                src = self._ymm[ctx["ridx"]]
                half = (src >> (imm * 128)) & ((1 << 128) - 1)
                self._sse_set_rm(ctx, half, 128)
            return True
        if op == 0x1D:                        # vcvtps2ph
            imm = self._fetch1()
            if not vex:
                return False
            vals = self._fp_unpack(b, width, False)
            out_w = 128 if width == 256 else 64
            packed = b"".join(struct.pack("<e", v) for v in vals)
            val = int.from_bytes(packed, "little")
            if is_reg:
                self._sse_set_rm(ctx, val, 128)
            else:
                self._write_int(rmv, val, out_w // 8)
            return True
        if op in (0x20, 0x22):                # pinsrb / pinsrd/q
            imm = self._fetch1()
            size = 1 if op == 0x20 else (8 if ctx["w"] else 4)
            src = self._get_reg(rmv, 4 if size < 8 else 8,
                                ctx["rex_present"]) if is_reg \
                else self._read_int(rmv, size)
            count = 16 // size
            shift = (imm % count) * size * 8
            base = self._sse_a(ctx, 128)
            merged = (base & ~(((1 << (size * 8)) - 1) << shift)) \
                | ((src & ((1 << (size * 8)) - 1)) << shift)
            self._sse_set_dest(ctx, merged, 128)
            return True
        if op == 0x21:                        # insertps
            imm = self._fetch1()
            src = self._ymm[rmv] if is_reg else self._read_int(rmv, 4)
            dword = (src >> (((imm >> 6) & 3) * 32)) & 0xFFFFFFFF \
                if is_reg else src
            base = self._sse_a(ctx, 128)
            pos = (imm >> 4) & 3
            result = (base & ~(0xFFFFFFFF << (pos * 32))) | (dword << (pos * 32))
            for i in range(4):
                if (imm >> i) & 1:
                    result &= ~(0xFFFFFFFF << (i * 32))
            self._sse_set_dest(ctx, result, 128)
            return True
        if op in (0x40, 0x41):                # dpps / dppd
            imm = self._fetch1()
            pd = op == 0x41
            av = self._fp_unpack(a, width, pd)
            bv = self._fp_unpack(b, width, pd)
            lane = 2 if pd else 4
            out = [0.0] * len(av)
            for base in range(0, len(av), lane):
                total = sum(av[base + i] * bv[base + i]
                            for i in range(lane)
                            if (imm >> (4 + i)) & 1)
                for i in range(lane):
                    if (imm >> i) & 1:
                        out[base + i] = total
            self._sse_set_dest(ctx, self._fp_pack(out, width, pd))
            return True
        if op in (0x4A, 0x4B, 0x4C):          # vblendvps/pd, vpblendvb
            imm = self._fetch1()
            if not vex:
                return False
            mask = self._ymm[(imm >> 4) & 15] & ((1 << width) - 1)
            lane = {0x4A: 32, 0x4B: 64, 0x4C: 8}[op]
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            mv = self._lanes(mask, width, lane)
            out = [y if (m >> (lane - 1)) & 1 else x
                   for x, y, m in zip(av, bv, mv)]
            self._sse_set_dest(ctx, self._pack_lanes(out, lane, width))
            return True
        if op in (0x60, 0x61, 0x62, 0x63):    # pcmp*str* (basic modes)
            imm = self._fetch1()
            return self._pcmpstr(ctx, op, imm)
        return False

    def _pcmpstr(self, ctx, op, imm):
        """pcmpestrm/i (60/61), pcmpistrm/i (62/63): byte/word formats,
        equal-any / ranges / equal-each / equal-ordered aggregation."""
        explicit = op in (0x60, 0x61)
        to_mask = op in (0x60, 0x62)
        a = self._sse_a(ctx, 128)
        b = self._sse_src(ctx, 128)
        fmt = imm & 3
        lane = 16 if fmt in (1, 3) else 8
        signed = fmt >= 2
        av = self._lanes(a, 128, lane, signed)
        bv = self._lanes(b, 128, lane, signed)
        n = len(av)
        if explicit:
            len_a = min(abs(self._sext_reg("rax")), n)
            len_b = min(abs(self._sext_reg("rdx")), n)
        else:
            len_a = next((i for i, v in enumerate(av) if v == 0), n)
            len_b = next((i for i, v in enumerate(bv) if v == 0), n)
        agg = (imm >> 2) & 3
        mask_bits = [0] * n
        if agg == 0:                          # equal any
            for j in range(len_b):
                if any(bv[j] == av[i] for i in range(len_a)):
                    mask_bits[j] = 1
        elif agg == 1:                        # ranges (pairs in a)
            for j in range(len_b):
                for i in range(0, len_a - 1, 2):
                    if av[i] <= bv[j] <= av[i + 1]:
                        mask_bits[j] = 1
        elif agg == 2:                        # equal each
            for j in range(n):
                va = av[j] if j < len_a else 0
                vb = bv[j] if j < len_b else 0
                mask_bits[j] = 1 if va == vb else 0
        else:                                 # equal ordered (substring)
            if len_a == 0:
                mask_bits = [1] * n
            else:
                for j in range(len_b):
                    if bv[j:j + len_a] == av[:len_a]:
                        for k in range(j, n):
                            mask_bits[k] = 1
                        break
        polarity = (imm >> 4) & 3
        if polarity == 1:
            mask_bits = [1 - m for m in mask_bits]
        elif polarity == 3:
            mask_bits = [1 - m if j < len_b else m
                         for j, m in enumerate(mask_bits)]
        self.cf = any(mask_bits)
        self.zf = len_b < n
        self.sf = len_a < n
        self.of = bool(mask_bits[0]) if mask_bits else False
        self.pf = self.af = False
        if to_mask:
            if imm & 0x40:                    # bit mask in xmm0 low
                val = sum(m << j for j, m in enumerate(mask_bits))
            else:
                val = self._pack_lanes(
                    [((1 << lane) - 1) if m else 0 for m in mask_bits],
                    lane, 128)
            self._ymm[0] = val
        else:
            idx = next((j for j, m in enumerate(mask_bits) if m), n)
            self.reg["rcx"] = idx
        return True

    def _sext_reg(self, name):
        return _sext(self.reg[name], 64)

    # ---- VEX ---------------------------------------------------------------
    # ---- EVEX / AVX-512 ---------------------------------------------------
    def _exec_evex(self, start, seg_base, addr32):
        self._sync_zmm_in()
        try:
            self._exec_evex_inner(start, seg_base, addr32)
        finally:
            self._sync_zmm_out()

    def _evex_disp_scale(self, map_, op, pp, w, ll, broadcast, u=False):
        width = (128, 256, 512, 512)[ll]
        if broadcast:
            # FP16 embedded broadcast is a 16-bit element, except
            # the complex forms, which broadcast a 32-bit pair;
            # GFNI affine (W=1, U=0) broadcasts the 64-bit matrix.
            if u and map_ == 0x38 and op in (0x56, 0x57, 0xD6, 0xD7) \
                    and pp in (2, 3):
                return 4
            if u or (map_ == 0x3A and pp in (0, 2)
                     and op in (0x08, 0x0A, 0x26, 0x27, 0x52, 0x56,
                                0x57, 0x66, 0x67, 0xC2)):
                return 2
            return 8 if w else 4
        if map_ == 0x3A and ((op in (0x0A, 0x27, 0x53, 0x57, 0x67)
                              and pp == 0)
                             or (op == 0xC2 and pp == 2)):
            return 2                      # scalar sh (map 3A, U=0)
        if u:
            # AVX512-FP16 memory operand sizes (disp8 scaling)
            if map_ == 0x0F and pp == 2 and op in (
                    0x10, 0x11, 0x2C, 0x2D, 0x51, 0x58, 0x59, 0x5A,
                    0x5C, 0x5D, 0x5E, 0x5F, 0xC2):
                return 2                      # scalar sh forms
            if map_ == 0x0F and op in (0x2E, 0x2F, 0x6E, 0x7E):
                return 2                      # vcomish / vmovw m16
            if map_ == 0x0F and op == 0x1D and pp == 0:
                return 4                      # vcvtss2sh m32
            if map_ == 0x0F and op == 0x5A and pp == 3:
                return 8                      # vcvtsd2sh m64
            if map_ == 0x0F and op in (0x2A, 0x7B) and pp == 2:
                return 8 if w else 4          # vcvtsi2sh / vcvtusi2sh
            if map_ == 0x0F and op in (0x78, 0x79) and pp == 2:
                return 2                      # vcvt(t)sh2usi
            if map_ == 0x38 and op == 0x13 and pp == 0:
                return 2                      # vcvtsh2ss
            if map_ == 0x38 and op in (0x4D, 0x4F, 0x43, 0x2D):
                return 2                      # scalar rcp/rsqrt/getexp/
                                              # scalef sh
            if map_ == 0x38 and op in (0x57, 0xD7) and pp in (2, 3):
                return 4                      # scalar complex pair
            if map_ == 0x3A and op in (0x0A, 0x67):
                return 2                      # vrndscalesh / vfpclasssh
            if map_ == 0x38 and op == 0x13:
                return width // 16            # vcvtph2psx half input
            if map_ == 0x0F and op == 0x5A and pp == 0:
                return width // 32            # vcvtph2pd quarter input
            if map_ == 0x0F and op in (0x78, 0x79) and pp == 1:
                return width // 32            # vcvt(t)ph2uqq quarter
            if map_ == 0x0F and op in (0x5B, 0x78, 0x79) and pp in (0, 1, 2) \
                    and not (op == 0x5B and pp == 0):
                return width // 16            # vcvt(t)ph2dq/udq
            if map_ == 0x0F and op in (0x7A, 0x7B) and pp == 1:
                return width // 32            # vcvt(t)ph2qq quarter
            return width // 8
        if map_ == 0x38 and op in (0x90, 0x91, 0x92, 0x93,
                                   0xA0, 0xA1, 0xA2, 0xA3):
            return 8 if w else 4                    # gather/scatter elem
        if map_ == 0x38 and op in (0x62, 0x63):
            return 2 if w else 1                    # expand/compress b/w
        if map_ == 0x38 and op in (0x88, 0x89, 0x8A, 0x8B):
            return 8 if w else 4                    # expand/compress d/q
        if map_ == 0x38 and op in (0x18, 0x58, 0x78):
            return 4
        if map_ == 0x38 and op in (0x19, 0x59):
            return 8
        if map_ == 0x38 and op == 0x79:
            return 2
        if map_ == 0x38 and op in (0x1A, 0x5A):
            return 16
        if map_ == 0x38 and op in (0x1B, 0x5B):
            return 32                     # vbroadcastf/i32x8, f64x4
        if map_ == 0x38 and pp == 1 and op in (0x2D, 0x43, 0x4D,
                                               0x4F):
            return 8 if w else 4          # scalar scalef/getexp/
                                          # rcp14/rsqrt14 ss/sd
        if map_ == 0x3A and pp == 1 and op in (0x51, 0x53, 0x55,
                                               0x57, 0x67):
            return 8 if w else 4          # scalar range/minmax/
                                          # fixup/reduce/fpclass ss/sd
        if map_ == 0x3A and op in (0x1A, 0x1B, 0x3A, 0x3B):
            return 32                     # insert/extract x8 (ymm)
        if map_ == 0x0F and pp in (2, 3) and op in (
                0x10, 0x11, 0x2A, 0x2C, 0x2D, 0x2E, 0x2F, 0x51, 0x58,
                0x59, 0x5A, 0x5C, 0x5D, 0x5E, 0x5F, 0xC2):
            return 8 if pp == 2 else 4              # scalar sd/ss
        if map_ == 0x0F and op in (0x6E, 0x7E, 0xD6):
            return 8 if w else 4                    # vmovd/vmovq
        if map_ == 0x3A and op in (0x18, 0x19, 0x38, 0x39):
            return 16                               # insert/extract x4/x2
        if map_ == 0x0F and op == 0x5A and pp == 0:
            return width // 16                      # vcvtps2pd half input
        if map_ == 0x0F and ((op == 0xE6 and pp == 2 and not w)
                             or (op == 0x7A and pp == 2 and not w)
                             or (op in (0x78, 0x79, 0x7A, 0x7B)
                                 and pp == 1 and not w)):
            # half-width source: vcvtdq2pd / vcvtudq2pd /
            # vcvt(t)ps2qq / vcvt(t)ps2uqq (LL = dest width)
            return width // 16
        if map_ == 0x38 and 0x10 <= op <= 0x35 and (op & 0x0F) <= 5:
            # pmovsx/zx (66, op>=0x20): memory holds the narrow source;
            # pmov down-convert (F3): memory holds the narrow result.
            if pp == 2:                             # F3 down-convert
                src_lane, dst_lane = ((16, 8), (32, 8), (64, 8),
                                      (32, 16), (64, 16),
                                      (64, 32))[op & 0x0F]
                return (width // src_lane) * (dst_lane // 8)
            if op >= 0x20:                          # 66 up-convert
                src_lane, dst_lane = ((8, 16), (8, 32), (8, 64),
                                      (16, 32), (16, 64),
                                      (32, 64))[op & 0x0F]
                return (width // dst_lane) * (src_lane // 8)
            return width // 8
        if map_ == 0x38 and op == 0x13:
            return width // 16                      # vcvtph2ps
        if map_ == 0x3A and op == 0x1D:
            return width // 16                      # vcvtps2ph store
        return width // 8

    def _decode_evex_modrm(self, r_ext, x_ext, b_ext, seg_base, addr32,
                           disp_scale, imm_len=0):
        modrm = self._fetch1()
        mod, reg, rm = modrm >> 6, (modrm >> 3) & 7, modrm & 7
        ridx = reg | r_ext
        if mod == 3:
            # rm register: bit3 from EVEX.B, bit4 from EVEX.X
            return ridx, True, rm | b_ext | (x_ext << 1)
        if rm == 4:                       # SIB
            sib = self._fetch1()
            scale = 1 << (sib >> 6)
            index = ((sib >> 3) & 7) | (x_ext >> 1)
            base = (sib & 7) | b_ext
            if mod == 0 and (sib & 7) == 5:
                # disp32 absolute, no base (not RIP-relative)
                addr = self._fetch_int(4, signed=True) & MASK64
            else:
                addr = self.reg[REGS[base & 15]]
                if mod == 1:
                    addr = (addr + self._fetch_int(1, signed=True)
                            * disp_scale) & MASK64
                elif mod == 2:
                    addr = (addr + self._fetch_int(4, signed=True)) & MASK64
            if ((sib >> 3) & 7) != 4 or x_ext:
                addr = (addr + self.reg[REGS[index & 15]] * scale) & MASK64
        elif mod == 0 and rm == 5:        # RIP-relative
            disp = self._fetch_int(4, signed=True)
            addr = (self.rip + imm_len + disp) & MASK64
        else:
            addr = self.reg[REGS[(rm | b_ext) & 15]]
            if mod == 1:
                addr = (addr + self._fetch_int(1, signed=True)
                        * disp_scale) & MASK64
            elif mod == 2:
                addr = (addr + self._fetch_int(4, signed=True)) & MASK64
        if addr32:
            addr &= 0xFFFFFFFF
        return ridx, False, (addr + seg_base) & MASK64

    def _exec_evex_inner(self, start, seg_base, addr32):
        p0 = self._fetch1()
        p1 = self._fetch1()
        p2 = self._fetch1()
        r_ext = ((0 if p0 & 0x80 else 1) << 3) | ((0 if p0 & 0x10 else 1) << 4)
        x_ext = (0 if p0 & 0x40 else 1) << 3
        b_ext = (0 if p0 & 0x20 else 1) << 3
        # EVEX.U bit (P0 bit2): AVX512-FP16 forms; they alias the
        # ps/pd encodings, so ctx["u"] must gate every FP16 decode.
        u_bit = bool(p0 & 0x04)
        mm = p0 & 3
        map_ = {1: 0x0F, 2: 0x38, 3: 0x3A}.get(mm)
        if map_ is None:
            raise UnsupportedOpcode(0x62, start, f"EVEX mm {mm}")
        w = (p1 >> 7) & 1
        vvvv = (~(p1 >> 3)) & 0xF
        pp = p1 & 3
        prefix = (0, 0x66, 0xF3, 0xF2)[pp]
        zeroing = bool(p2 & 0x80)
        ll = (p2 >> 5) & 3
        broadcast = bool(p2 & 0x10)
        v_ext = 0 if p2 & 0x08 else 1
        src1_idx = vvvv | (v_ext << 4)
        mask_idx = p2 & 7
        op = self._fetch1()
        width = (128, 256, 512)[ll] if ll < 3 else 512
        if ll == 3 and not broadcast:
            raise UnsupportedOpcode(op, start, "EVEX LL=3")
        # embedded rounding: b=1 with register operand; LL = rounding
        # mode, vector length is 512.  Only RN (LL=0) is implemented;
        # directed modes raise UnsupportedOpcode (measurable).
        scale = self._evex_disp_scale(map_, op, pp, w, ll, broadcast,
                                      u_bit)
        vsib = None
        if map_ == 0x38 and op in (0x90, 0x91, 0x92, 0x93,
                                   0xA0, 0xA1, 0xA2, 0xA3):
            ridx, base, index_reg, sib_scale = self._decode_vsib(
                (r_ext >> 3) & 1, (x_ext >> 3) & 1, (b_ext >> 3) & 1,
                seg_base, addr32, index_ext=v_ext << 4, disp_scale=scale)
            ridx |= r_ext & 16
            is_reg, rmv = False, base
            vsib = (base, index_reg, sib_scale)
        else:
            imm_len = 1 if map_ == 0x3A or (map_ == 0x0F and op in
                                            (0x70, 0x71, 0x72, 0x73,
                                             0xC2, 0xC4, 0xC5,
                                             0xC6)) else 0
            ridx, is_reg, rmv = self._decode_evex_modrm(
                r_ext, x_ext, b_ext, seg_base, addr32, scale,
                imm_len=imm_len)
        er_mode = None
        if broadcast and is_reg:
            # Embedded rounding {rn/rd/ru/rz-sae}: LL is the
            # rounding mode, packed forms are 512-bit, scalar
            # forms stay 128-bit.  Directed modes (LL != 0) exist
            # only on instructions with rounding control; on any
            # other form the encoding is #UD on hardware, reported
            # here as UnsupportedOpcode instead of silently
            # executing with RN.  LL == 0 is {rn-sae} on those
            # forms and plain {sae} on the sae-only forms (trunc
            # converts, min/max, getexp, comi, exact widening
            # converts); the encoding is identical, so the LL == 0
            # whitelist is ER-allowed union sae-only, enforced the
            # same way -- {sae} anywhere else is #UD too.
            if ll != 0 and not self._evex_er_allowed(
                    map_, op, pp, w, u_bit):
                raise UnsupportedOpcode(
                    op, start,
                    "EVEX directed embedded rounding on form "
                    "without rounding control")
            if ll == 0 and not self._evex_sae_allowed(
                    map_, op, pp, w, u_bit):
                raise UnsupportedOpcode(
                    op, start,
                    "EVEX {sae} on form without rounding/sae "
                    "control")
            er_mode = ll
            width = 128 if self._evex_is_scalar(map_, op, pp, u_bit) \
                else 512
            broadcast = False
        ctx = {"prefix": prefix, "pp": pp, "w": w, "ll": ll,
               "u": u_bit, "er": er_mode,
               "width": width, "ridx": ridx, "rm": (is_reg, rmv),
               "src1": src1_idx, "mask": mask_idx, "zeroing": zeroing,
               "broadcast": broadcast, "start": start, "op": op,
               "map": map_, "vsib": vsib, "vex": {"L": 1 if width == 256 else 0,
                                    "vvvv": src1_idx & 15, "W": w},
               "rex_present": True}
        if not self._evex_exec(ctx, map_, op):
            raise UnsupportedOpcode(
                op, start,
                f"EVEX map {map_:02x} op {op:02x} pp {pp} W {w} "
                f"LL {ll} (outside implemented AVX-512 subset)")

    @staticmethod
    def _evex_is_scalar(map_, op, pp, u_bit):
        """Scalar (128-bit dest) EVEX forms, for RN-SAE width and
        LL validation.  FMA scalar ops have an odd low nibble."""
        if map_ == 0x38 and 0x96 <= op <= 0xBF and (op & 0x0F) >= 0x6:
            return (op & 0x0F) in (0x9, 0xB, 0xD, 0xF)
        if u_bit:
            if map_ == 0x0F:
                return (pp == 2 and op in (
                    0x10, 0x11, 0x2A, 0x2C, 0x2D, 0x51, 0x58, 0x59,
                    0x5A, 0x5C, 0x5D, 0x5E, 0x5F, 0x7B, 0xC2)) or \
                    op in (0x2E, 0x2F, 0x6E, 0x7E) or \
                    (op == 0x1D and pp == 0) or \
                    (op == 0x5A and pp == 3) or \
                    (op in (0x78, 0x79) and pp == 2)
            if map_ == 0x38:
                return op in (0x4D, 0x4F, 0x43, 0x2D) or \
                    (op == 0x13 and pp == 0) or \
                    (op in (0x57, 0xD7) and pp in (2, 3))
            return op in (0x0A, 0x27, 0x53, 0x57, 0x67)
        if map_ == 0x3A:
            return op in (0x0A, 0x27, 0x51, 0x53, 0x55, 0x57,
                          0x67) or (op == 0xC2 and pp == 2)
        if map_ == 0x38 and pp == 1 and op in (0x2D, 0x43, 0x4D,
                                               0x4F):
            return True                   # scalar ss/sd forms
        return map_ == 0x0F and pp in (2, 3) and op in (
            0x10, 0x11, 0x2A, 0x2C, 0x2D, 0x51, 0x52, 0x53, 0x58,
            0x59, 0x5A, 0x5C, 0x5D, 0x5E, 0x5F, 0xC2)

    @staticmethod
    def _evex_er_allowed(map_, op, pp, w, u_bit):
        """Forms with EVEX rounding control ({rd/ru/rz-sae}) among
        the implemented subset, assembler-verified (clang).  The
        512-bit operand (source or dest) is what frees LL for the
        rounding mode; exact widening converts whose LL is the
        dest length (vcvtdq2pd/vcvtudq2pd) and truncating
        converts cannot carry directed rounding."""
        if u_bit:                             # AVX512-FP16
            if map_ == 0x0F:
                if op in (0x51, 0x58, 0x59, 0x5C, 0x5E) \
                        and pp in (0, 2) and not w:
                    return True               # arith/sqrt ph+sh
                # vcvtsi2sh/vcvtusi2sh take neither ER nor {sae}
                # (assembler-verified), like ps/pd si2ss/sd below
                if op == 0x2D and pp == 2:
                    return True               # vcvtsh2si
                if op == 0x79 and pp == 2:
                    return True               # vcvtsh2usi
                if op == 0x1D and pp == 0 and not w:
                    return True               # vcvtss2sh
                if op == 0x5A and pp == 3 and w:
                    return True               # vcvtsd2sh
                if op == 0x1D and pp == 1 and not w:
                    return True               # vcvtps2phx (src 512)
                if op == 0x5A and pp == 1 and w:
                    return True               # vcvtpd2ph (src 512)
                if op == 0x5B and pp == 0:
                    return True               # vcvtqq2ph/vcvtdq2ph
                if op == 0x5B and pp == 1 and not w:
                    return True               # vcvtph2dq
                if op == 0x7A and pp == 3:
                    return True               # vcvtuqq2ph/vcvtudq2ph
                if op == 0x79 and pp in (0, 1) and not w:
                    return True               # vcvtph2udq/vcvtph2uqq
                if op == 0x7B and pp == 1 and not w:
                    return True               # vcvtph2qq
                if op == 0x7D and not w:
                    return True               # vcvtph2(u)w/(u)w2ph
                return False
            if map_ == 0x38:
                if pp in (2, 3) and op in (0x56, 0x57, 0xD6, 0xD7) \
                        and not w:
                    return True               # complex FMA/mul
                if pp == 1 and 0x96 <= op <= 0xBF \
                        and (op & 0x0F) >= 0x6 and not w:
                    return True               # FMA ph/sh
                if op in (0x2C, 0x2D) and pp == 1 and not w:
                    return True               # vscalefph/sh
                return False
            return False
        if map_ == 0x0F:
            if op in (0x51, 0x58, 0x59, 0x5C, 0x5E):
                return True                   # arith/sqrt ps/pd/ss/sd
            if op == 0x5A and pp == 3:
                return True                   # vcvtsd2ss
            if op == 0x5A and pp == 1:
                return True                   # vcvtpd2ps (src 512)
            if op == 0xE6 and pp == 3 and w:
                return True                   # vcvtpd2dq (src 512)
            if op == 0xE6 and pp == 2 and w:
                return True                   # vcvtqq2pd
            if op == 0x5B and pp == 0:
                return True                   # vcvtdq2ps/vcvtqq2ps
            if op == 0x5B and pp == 1 and not w:
                return True                   # vcvtps2dq
            if op == 0x7A and (pp == 3 or (pp == 2 and w)):
                return True   # vcvtudq2ps/vcvtuqq2ps/vcvtuqq2pd
            if op == 0x79 and pp in (0, 1):
                return True   # vcvtps/pd2udq, vcvtps/pd2uqq
            if op == 0x7B and pp == 1:
                return True                   # vcvtps2qq/vcvtpd2qq
            if op == 0x2D and pp in (2, 3):
                return True                   # vcvtss/sd2si
            if op == 0x79 and pp in (2, 3):
                return True                   # vcvtss/sd2usi
            return False
        if map_ == 0x38:
            if pp == 1 and 0x96 <= op <= 0xBF and (op & 0x0F) >= 0x6:
                return True                   # FMA ps/pd/ss/sd
            if op in (0x2C, 0x2D) and pp == 1:
                return True                   # vscalefps/pd/ss/sd
            return False
        return False

    @staticmethod
    def _evex_sae_allowed(map_, op, pp, w, u_bit):
        """Forms accepting LL == 0 with b == 1: {rn-sae} on the
        rounding-control forms above, plain {sae} on the sae-only
        forms below (assembler-verified).  Everything else with
        that encoding is #UD on hardware."""
        if X86Min._evex_er_allowed(map_, op, pp, w, u_bit):
            return True
        if u_bit:                             # AVX512-FP16
            if map_ == 0x0F:
                if op in (0x5D, 0x5F) and pp in (0, 2) and not w:
                    return True               # vmin/maxph/sh
                if op in (0x2E, 0x2F) and pp == 0 and not w:
                    return True               # v(u)comish
                if op == 0x5A and pp in (0, 2) and not w:
                    return True               # vcvtph2pd/vcvtsh2sd
                if op == 0x5B and pp == 2 and not w:
                    return True               # vcvttph2dq
                if op == 0x7A and pp == 1 and not w:
                    return True               # vcvttph2qq
                if op == 0x78 and pp in (0, 1) and not w:
                    return True               # vcvttph2udq/uqq
                if op == 0x7C and pp in (0, 1) and not w:
                    return True               # vcvttph2(u)w
                if op == 0x2C and pp == 2:
                    return True               # vcvttsh2si
                if op == 0x78 and pp == 2:
                    return True               # vcvttsh2usi
                return False
            if map_ == 0x38:
                if op in (0x42, 0x43) and pp == 1 and not w:
                    return True               # vgetexpph/sh
                if op == 0x13 and pp in (0, 1) and not w:
                    return True               # vcvtph2psx/vcvtsh2ss
                return False
            return False
        if map_ == 0x0F:
            if op in (0x5D, 0x5F):
                return True                   # vmin/max ps/pd/ss/sd
            if op in (0x2E, 0x2F) and pp in (0, 1):
                return True                   # v(u)comiss/sd
            if op == 0x5A and pp in (0, 2):
                return True                   # vcvtps2pd/vcvtss2sd
            if op == 0x5B and pp == 2 and not w:
                return True                   # vcvttps2dq
            if op == 0xE6 and pp == 1 and w:
                return True                   # vcvttpd2dq
            if op == 0x78 and pp in (0, 1):
                return True   # vcvttps/pd2udq, vcvttps/pd2uqq
            if op == 0x7A and pp == 1:
                return True                   # vcvttps2qq/vcvttpd2qq
            if op == 0x2C and pp in (2, 3):
                return True                   # vcvttss/sd2si
            if op == 0x78 and pp in (2, 3):
                return True                   # vcvttss/sd2usi
            return False
        if map_ == 0x38:
            if op in (0x42, 0x43) and pp == 1:
                return True                   # vgetexpps/pd/ss/sd
            return False
        if map_ == 0x3A and pp == 1 and op in (
                0x26, 0x27, 0x50, 0x51, 0x52, 0x53, 0x54, 0x55,
                0x56, 0x57):
            return True                       # getmant/range/minmax/
                                              # fixup/reduce {sae} only
        if map_ == 0x3A and pp == 0 and not w and op in (0x52,
                                                          0x53):
            return True                       # vminmaxph/sh {sae}
        return False

    # EVEX operand helpers -------------------------------------------------
    def _evex_src2(self, ctx, width=None):
        width = width or ctx["width"]
        is_reg, rmv = ctx["rm"]
        if ctx["broadcast"] and not is_reg:
            if ctx.get("u") and ctx.get("map") == 0x38 and \
                    ctx.get("op") in (0x56, 0x57, 0xD6, 0xD7) and \
                    ctx.get("pp") in (2, 3):
                elem = 32                 # complex pair broadcast
            else:
                elem = 16 if ctx.get("u") or (
                    ctx.get("map") == 0x3A and ctx.get("pp") in (0, 2)
                    and ctx.get("op") in (0x08, 0x0A, 0x26, 0x27,
                                          0x52, 0x53, 0x56, 0x57,
                                          0x66, 0x67, 0xC2)) \
                    else (64 if ctx["w"] else 32)
            v = self._read_int(rmv, elem // 8)
            return self._pack_lanes([v] * (width // elem), elem, width)
        if is_reg:
            return self._zmm[rmv] & ((1 << width) - 1)
        return self._read_int(rmv, width // 8)

    def _evex_src1(self, ctx, width=None):
        width = width or ctx["width"]
        return self._zmm[ctx["src1"]] & ((1 << width) - 1)

    def _evex_dest_old(self, ctx, width=None):
        width = width or ctx["width"]
        return self._zmm[ctx["ridx"]] & ((1 << width) - 1)

    def _evex_set_dest(self, ctx, val, lane_bits, width=None):
        """Write dest with writemask (merging or zeroing).  Bits above
        width are zeroed (EVEX dest is fully written at its VL)."""
        width = width or ctx["width"]
        if ctx["mask"]:
            old = self._evex_dest_old(ctx, width)
            kbits = self.k[ctx["mask"]]
            out = 0
            for i in range(width // lane_bits):
                lane_mask = ((1 << lane_bits) - 1) << (i * lane_bits)
                if (kbits >> i) & 1:
                    out |= val & lane_mask
                elif not ctx["zeroing"]:
                    out |= old & lane_mask
            val = out
        self._zmm[ctx["ridx"]] = val & ((1 << width) - 1)

    def _evex_set_dest_k(self, ctx, bits):
        if ctx["mask"]:
            bits &= self.k[ctx["mask"]]
        self.k[ctx["ridx"] & 7] = bits & MASK64

    def _evex_scalar_dest(self, ctx, low_val, pd):
        lane = 64 if pd else 32
        base = self._evex_src1(ctx, 128)
        if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
            low = 0 if ctx["zeroing"] else base & ((1 << lane) - 1)
        else:
            low = low_val & ((1 << lane) - 1)
        merged = (base & ~((1 << lane) - 1)) | low
        self._zmm[ctx["ridx"]] = merged & ((1 << 128) - 1)

    def _evex_scalar_dest16(self, ctx, low_val, base=None):
        """FP16 scalar dest: low 16 bits from low_val (writemask
        bit0 applies), bits 127:16 from base (default src1)."""
        if base is None:
            base = self._evex_src1(ctx, 128)
        if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
            low = 0 if ctx["zeroing"] else base & 0xFFFF
        else:
            low = low_val & 0xFFFF
        self._zmm[ctx["ridx"]] = ((base & ~0xFFFF) | low) \
            & ((1 << 128) - 1)

    def _evex_scalar_dest32(self, ctx, low_val):
        """Complex scalar dest: low 32-bit pair from low_val
        (writemask bit0 applies), bits 127:32 from src1."""
        base = self._evex_src1(ctx, 128)
        if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
            low = 0 if ctx["zeroing"] else base & 0xFFFFFFFF
        else:
            low = low_val & 0xFFFFFFFF
        self._zmm[ctx["ridx"]] = ((base & ~0xFFFFFFFF) | low) \
            & ((1 << 128) - 1)

    def _evex_exec(self, ctx, map_, op):
        prefix, width, w = ctx["prefix"], ctx["width"], ctx["w"]
        is_reg, rmv = ctx["rm"]
        pd = bool(w)

        def fp_lanes(val, pd_=None, width_=None):
            return self._fp_unpack(val, width_ or width,
                                   pd if pd_ is None else pd_)

        def lane_op(lane, fn, signed=False, a=None, b=None):
            av = self._lanes(self._evex_src1(ctx) if a is None else a,
                             width, lane, signed)
            bv = self._lanes(self._evex_src2(ctx) if b is None else b,
                             width, lane, signed)
            return self._pack_lanes([fn(x, y) for x, y in zip(av, bv)],
                                    lane, width)

        if ctx.get("u") or (map_ == 0x3A and not w
                            and op in (0x08, 0x0A, 0x26, 0x27, 0x52,
                                       0x53, 0x56, 0x57, 0x66, 0x67,
                                       0xC2)
                            and ctx["pp"] in (0, 2)):
            # map-3A FP16 forms (vcmpph/vrndscaleph/vfpclassph/
            # vgetmantph/vreduceph) encode with U=0 and pp=0/2,
            # unlike the U=1 forms
            return self._evex_fp16(ctx, map_, op)
        # ---- gather (0F38 90-93) / scatter (0F38 A0-A3): VSIB forms
        # decoded in _exec_evex_inner.
        if map_ == 0x38 and op in (0x90, 0x91, 0x92, 0x93):
            return self._evex_gather(ctx, op)
        if map_ == 0x38 and op in (0xA0, 0xA1, 0xA2, 0xA3):
            return self._evex_scatter(ctx, op)

        if map_ == 0x0F:
            return self._evex_0f(ctx, op, fp_lanes, lane_op)
        if map_ == 0x38:
            return self._evex_38(ctx, op, fp_lanes, lane_op)
        return self._evex_3a(ctx, op, fp_lanes, lane_op)

    def _evex_fp16(self, ctx, map_, op):
        """AVX512-FP16 (EVEX.U=1, plus the U=0 map-3A imm8 forms).
        Returns False for forms outside the implemented subset
        (invalid pp/W/LL combinations, complex dest==src), which
        the caller reports as UnsupportedOpcode."""
        from fractions import Fraction
        pp, w, width, ll = ctx["pp"], ctx["w"], ctx["width"], ctx["ll"]
        is_reg, rmv = ctx["rm"]
        scalar = self._evex_is_scalar(map_, op, pp, ctx.get("u"))
        er = ctx.get("er") or 0
        if scalar and ll != 0 and ctx.get("er") is None:
            # LL must be 0 for scalar forms (embedded rounding
            # already folded LL into ctx["er"]/width)
            if width != 128:
                return False

        def src2_lanes(src_width=None):
            sw = src_width or width
            return self._lanes(self._evex_src2(ctx, sw), sw, 16)

        def src1_lanes():
            return self._lanes(self._evex_src1(ctx), width, 16)

        def set_packed(bits_list, lane=16, dest_width=None):
            dw = dest_width or width
            self._evex_set_dest(
                ctx, self._pack_lanes(bits_list, lane, dw), lane,
                width=dw)

        # ---------------- map 0F ----------------
        if map_ == 0x0F:
            if op in (0x51, 0x58, 0x59, 0x5C, 0x5D, 0x5E, 0x5F) \
                    and pp in (0, 2) and not w:
                names = {0x58: "add", 0x59: "mul", 0x5C: "sub",
                         0x5D: "min", 0x5E: "div", 0x5F: "max"}
                if pp == 2:                   # scalar sh
                    b = src2_lanes(128)[0]
                    if op == 0x51:
                        r = self._h_unary("sqrt", b, er)
                    else:
                        a = self._lanes(self._evex_src1(ctx, 128),
                                        128, 16)[0]
                        r = self._h_arith(names[op], a, b, er)
                    self._evex_scalar_dest16(ctx, r)
                else:                         # packed ph
                    bv = src2_lanes()
                    if op == 0x51:
                        out = [self._h_unary("sqrt", y, er)
                               for y in bv]
                    else:
                        av = src1_lanes()
                        out = [self._h_arith(names[op], x, y, er)
                               for x, y in zip(av, bv)]
                    set_packed(out)
                return True
            if op in (0x10, 0x11) and pp == 2 and not w:
                if op == 0x10:                # vmovsh load / merge
                    if is_reg:
                        low = self._zmm[rmv] & 0xFFFF
                        self._evex_scalar_dest16(ctx, low)
                    else:
                        low = self._read_int(rmv, 2)
                        base = self._evex_dest_old(ctx, 128) \
                            if ctx["mask"] else 0
                        self._evex_scalar_dest16(ctx, low, base=base)
                else:                         # vmovsh store
                    low = self._zmm[ctx["ridx"]] & 0xFFFF
                    if is_reg:
                        base = self._evex_src1(ctx, 128)
                        if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
                            low = 0 if ctx["zeroing"] else base & 0xFFFF
                        self._zmm[rmv] = ((base & ~0xFFFF) | low) \
                            & ((1 << 128) - 1)
                    elif not ctx["mask"] or (self.k[ctx["mask"]] & 1):
                        self._write_int(rmv, low, 2)
                return True
            if op == 0x6E and pp == 2 and not w and is_reg:
                # vmovw xmm, xmm (pp=F3 distinguishes from GPR form)
                low = self._zmm[rmv] & 0xFFFF
                base = self._evex_dest_old(ctx, 128) \
                    if ctx["mask"] and not ctx["zeroing"] else 0
                self._evex_scalar_dest16(ctx, low, base=base)
                return True
            if op in (0x6E, 0x7E) and pp == 1 and not w:
                if op == 0x6E:                # vmovw xmm, r32/m16
                    if is_reg:
                        low = self._get_reg(rmv, 4, True) & 0xFFFF
                    else:
                        low = self._read_int(rmv, 2)
                    base = self._evex_dest_old(ctx, 128) \
                        if ctx["mask"] and not ctx["zeroing"] else 0
                    self._evex_scalar_dest16(ctx, low, base=base)
                else:                         # vmovw r/m16, xmm
                    low = self._zmm[ctx["ridx"]] & 0xFFFF
                    if is_reg:
                        self._set_reg(rmv, low, 4, True)
                    elif not ctx["mask"] or (self.k[ctx["mask"]] & 1):
                        self._write_int(rmv, low, 2)
                return True
            if op in (0x2E, 0x2F) and pp == 0 and not w:
                a = self._h_to_float(
                    self._zmm[ctx["ridx"]] & 0xFFFF)
                b = self._h_to_float(src2_lanes(128)[0])
                self.of = self.sf = self.af = False
                if math.isnan(a) or math.isnan(b):
                    self.zf = self.pf = self.cf = True
                elif a > b:
                    self.zf = self.pf = self.cf = False
                elif a < b:
                    self.zf = self.pf = False
                    self.cf = True
                else:
                    self.zf = True
                    self.pf = self.cf = False
                return True
            if op == 0x2A and pp == 2:        # vcvtsi2sh
                size = 8 if w else 4
                src = self._get_reg(rmv, size, True) if is_reg \
                    else self._read_int(rmv, size)
                val = _sext(src, size * 8)
                self._evex_scalar_dest16(
                    ctx, self._fraction_to_h_bits(
                        Fraction(val), mode=er))
                return True
            if op == 0x7B and pp == 2:        # vcvtusi2sh
                size = 8 if w else 4
                src = self._get_reg(rmv, size, True) if is_reg \
                    else self._read_int(rmv, size)
                self._evex_scalar_dest16(
                    ctx, self._fraction_to_h_bits(
                        Fraction(src), mode=er))
                return True
            if op in (0x2C, 0x2D) and pp == 2 and not ctx["broadcast"]:
                # vcvttsh2si / vcvtsh2si
                bits = src2_lanes(128)[0]
                val = self._h_to_float(bits)
                size = 8 if w else 4
                lo = -(1 << (size * 8 - 1))
                if math.isnan(val) or math.isinf(val):
                    result = lo
                else:
                    result = int(val) if op == 0x2C else \
                        self._round_to_int_mode(val, er)
                    if not lo <= result <= -lo - 1:
                        result = lo
                self._set_reg(ctx["ridx"], result, size, True)
                return True
            if op in (0x78, 0x79) and pp == 2:
                # vcvttsh2usi / vcvtsh2usi; indefinite = 0x8000...
                bits = src2_lanes(128)[0]
                val = self._h_to_float(bits)
                size = 8 if w else 4
                if math.isnan(val) or math.isinf(val) or \
                        (op == 0x78 and val < -0.5) or \
                        (op != 0x78 and er == 0 and val < -0.5):
                    result = 1 << (size * 8 - 1)
                else:
                    result = int(val) if op == 0x78 else \
                        self._round_to_int_mode(val, er)
                    if result < 0:
                        # only reachable as -0.x truncating to 0
                        # in the trunc form; a directed/RN result
                        # below 0 is out of range (indefinite)
                        result = 0 if op == 0x78 else \
                            1 << (size * 8 - 1)
                    if result > (1 << (size * 8)) - 1:
                        result = 1 << (size * 8 - 1)
                self._set_reg(ctx["ridx"], result, size, True)
                return True
            if op == 0x1D and pp == 0 and not w:
                # vcvtss2sh scalar
                raw = self._evex_src2(ctx, 128) & 0xFFFFFFFF
                val = struct.unpack("<f", raw.to_bytes(4, "little"))[0]
                if math.isnan(val):
                    r = 0x7E00
                elif math.isinf(val):
                    r = 0xFC00 if val < 0 else 0x7C00
                else:
                    r = self._fraction_to_h_bits(
                        Fraction(val),
                        neg_zero=math.copysign(1.0, val) < 0,
                        mode=er)
                self._evex_scalar_dest16(ctx, r)
                return True
            if op == 0x1D and pp == 1 and not w:
                # vcvtps2phx: LL = source width, dest half as wide
                vals = self._fp_unpack(self._evex_src2(ctx), width,
                                       False)
                out = [self._float_to_h_bits(v, er) for v in vals]
                set_packed(out, 16, dest_width=width // 2)
                return True
            if op == 0x5A:
                if pp == 0 and not w:         # vcvtph2pd
                    halves = src2_lanes(width // 4)
                    vals = [self._h_to_float(h) for h in halves]
                    self._evex_set_dest(
                        ctx, self._fp_pack(vals, width, True), 64)
                    return True
                if pp == 1 and w:             # vcvtpd2ph
                    vals = self._fp_unpack(self._evex_src2(ctx), width,
                                           True)
                    out = [self._float_to_h_bits(v, er) for v in vals]
                    set_packed(out, 16, dest_width=width // 4)
                    return True
                if pp == 2 and not w:         # vcvtsh2sd
                    val = self._h_to_float(src2_lanes(128)[0])
                    base = self._evex_src1(ctx, 128)
                    if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
                        low = 0 if ctx["zeroing"] else base & MASK64
                    else:
                        low = self._f64_bits(val)
                    self._zmm[ctx["ridx"]] = \
                        ((base & ~MASK64) | low) & ((1 << 128) - 1)
                    return True
                if pp == 3 and w:             # vcvtsd2sh
                    raw = self._evex_src2(ctx, 128) & MASK64
                    val = struct.unpack(
                        "<d", raw.to_bytes(8, "little"))[0]
                    self._evex_scalar_dest16(
                        ctx, self._float_to_h_bits(val, er))
                    return True
                return False
            # packed int<->ph converts (op/pp/W table in docstring
            # development notes; encodings clang-verified)
            conv = None
            if op == 0x5B and pp == 0:
                conv = ("to_ph", 64 if w else 32, True)   # qq/dq2ph
            elif op == 0x5B and pp in (1, 2) and not w:
                conv = ("to_int", 32, True)               # (t)ph2dq
            elif op == 0x7A and pp == 3:
                conv = ("to_ph", 64 if w else 32, False)  # uqq/udq2ph
            elif op == 0x7A and pp == 1 and not w:
                conv = ("to_int", 64, True)               # ttph2qq
            elif op == 0x7B and pp == 1 and not w:
                conv = ("to_int", 64, True)               # ph2qq
            elif op == 0x78 and pp in (0, 1) and not w:
                conv = ("to_int", 32 if pp == 0 else 64, False)
            elif op == 0x79 and pp in (0, 1) and not w:
                conv = ("to_int", 32 if pp == 0 else 64, False)
            elif op == 0x7C and pp in (0, 1) and not w:
                conv = ("to_int", 16, pp == 1)            # ttph2(u)w
            elif op == 0x7D and pp in (0, 1) and not w:
                conv = ("to_int", 16, pp == 1)            # ph2(u)w
            elif op == 0x7D and pp in (2, 3) and not w:
                conv = ("to_ph", 16, pp == 2)             # (u)w2ph
            if conv is not None and not ctx["broadcast"]:
                direction, lane, signed = conv
                trunc = op in (0x78, 0x7C) or \
                    (op == 0x5B and pp == 2) or (op == 0x7A and pp == 1)
                if direction == "to_ph":
                    ints = self._lanes(self._evex_src2(ctx), width,
                                       lane, signed=signed)
                    out = [self._fraction_to_h_bits(
                        Fraction(v), mode=er) for v in ints]
                    set_packed(out, 16,
                               dest_width=width * 16 // lane)
                else:
                    src_width = width * 16 // lane
                    halves = src2_lanes(src_width)
                    out = []
                    for h in halves:
                        val = self._h_to_float(h)
                        if signed:
                            lo = -(1 << (lane - 1))
                            if math.isnan(val) or math.isinf(val):
                                out.append(lo)
                                continue
                            r = int(val) if trunc else \
                                self._round_to_int_mode(val, er)
                            out.append(r if lo <= r <= -lo - 1 else lo)
                        else:
                            if math.isnan(val) or math.isinf(val) \
                                    or (er == 0 and val < -0.5):
                                out.append(1 << (lane - 1))
                                continue
                            r = int(val) if trunc else \
                                self._round_to_int_mode(val, er)
                            if r < 0:
                                r = 0 if er == 0 else \
                                    1 << (lane - 1)
                            out.append(
                                r if r <= (1 << lane) - 1
                                else 1 << (lane - 1))
                    set_packed(out, lane)
                return True
            return False
        # ---------------- map 38 ----------------
        if map_ == 0x38:
            if pp in (2, 3) and op in (0x56, 0x57, 0xD6, 0xD7) \
                    and not w:
                # complex multiply-add/multiply: pp=F3 normal,
                # pp=F2 conjugate-of-src2; op 56/57 accumulate
                # into dest, D6/D7 multiply only; 57/D7 are the
                # scalar (low pair) forms.  Masking/broadcast are
                # per 32-bit pair.  Architecturally dest must
                # differ from both source registers (#UD); report
                # unsupported instead of executing a form whose
                # hardware result is a fault.
                if ctx["ridx"] == ctx["src1"] or \
                        (is_reg and ctx["ridx"] == rmv):
                    return False
                conjugate = pp == 3
                accumulate = op in (0x56, 0x57)
                dest = self._lanes(self._evex_dest_old(ctx), width, 16)
                s1 = src1_lanes()
                s2 = src2_lanes()
                out = []
                for i in range(0, len(s1), 2):
                    re, im = self._h_complex_pair(
                        s1[i], s1[i + 1], s2[i], s2[i + 1],
                        dest[i], dest[i + 1], conjugate, accumulate,
                        er)
                    out += [re, im]
                if op in (0x57, 0xD7):
                    self._evex_scalar_dest32(
                        ctx, out[0] | (out[1] << 16))
                else:
                    set_packed([out[i] | (out[i + 1] << 16)
                                for i in range(0, len(out), 2)],
                               lane=32)
                return True
            if pp == 1 and 0x96 <= op <= 0xBF and (op & 0x0F) >= 0x6 \
                    and not w:
                # FMA ph/sh, same form/kind layout as ps/pd
                form = (op >> 4) & 3
                kind = op & 0x0F
                scalar_fma = kind in (0x9, 0xB, 0xD, 0xF)
                dest = self._lanes(self._evex_dest_old(ctx), width, 16)
                s1 = src1_lanes()
                s2 = src2_lanes()
                out = []
                for i, (d, x1, x2) in enumerate(zip(dest, s1, s2)):
                    if form == 1:
                        a, b, c = d, x2, x1
                    elif form == 2:
                        a, b, c = x1, d, x2
                    else:
                        a, b, c = x1, x2, d
                    if kind in (0x8, 0x9):
                        neg, sub = False, False
                    elif kind in (0xA, 0xB):
                        neg, sub = False, True
                    elif kind in (0xC, 0xD):
                        neg, sub = True, False
                    elif kind in (0xE, 0xF):
                        neg, sub = True, True
                    elif kind == 0x6:
                        neg, sub = False, (i % 2 == 0)
                    elif kind == 0x7:
                        neg, sub = False, (i % 2 == 1)
                    else:
                        return False
                    out.append(self._h_fma(a, b, c, neg, sub, er))
                if scalar_fma:
                    self._evex_scalar_dest16(ctx, out[0])
                else:
                    set_packed(out)
                return True
            if op == 0x13 and pp == 1 and not w:
                # vcvtph2psx: LL = dest width, source half as wide
                halves = src2_lanes(width // 2)
                vals = [self._h_to_float(h) for h in halves]
                self._evex_set_dest(
                    ctx, self._fp_pack(vals, width, False), 32)
                return True
            if op == 0x13 and pp == 0 and not w:
                # vcvtsh2ss scalar
                val = self._h_to_float(src2_lanes(128)[0])
                base = self._evex_src1(ctx, 128)
                if ctx["mask"] and not (self.k[ctx["mask"]] & 1):
                    low = 0 if ctx["zeroing"] else base & 0xFFFFFFFF
                else:
                    low = self._f32_bits(val)
                self._zmm[ctx["ridx"]] = \
                    ((base & ~0xFFFFFFFF) | low) & ((1 << 128) - 1)
                return True
            if op in (0x4C, 0x4E, 0x4D, 0x4F) and pp == 1 and not w:
                name = "rcp" if op in (0x4C, 0x4D) else "rsqrt"
                if op in (0x4D, 0x4F):        # scalar sh
                    r = self._h_unary(name, src2_lanes(128)[0])
                    self._evex_scalar_dest16(ctx, r)
                else:
                    set_packed([self._h_unary(name, y)
                                for y in src2_lanes()])
                return True
            if op in (0x42, 0x43) and pp == 1 and not w:
                if op == 0x43:                # vgetexpsh
                    r = self._h_unary("getexp", src2_lanes(128)[0])
                    self._evex_scalar_dest16(ctx, r)
                else:
                    set_packed([self._h_unary("getexp", y)
                                for y in src2_lanes()])
                return True
            if op in (0x2C, 0x2D) and pp == 1 and not w:
                # vscalefph / vscalefsh: a * 2^floor(b), exact
                def scalef(a_bits, b_bits):
                    if self._h_is_nan(a_bits):
                        return a_bits | 0x0200
                    if self._h_is_nan(b_bits):
                        return b_bits | 0x0200
                    a = self._h_to_float(a_bits)
                    b = self._h_to_float(b_bits)
                    if math.isinf(a) or a == 0:
                        return a_bits
                    if math.isinf(b):
                        if b > 0:
                            return (a_bits & 0x8000) | 0x7C00
                        return a_bits & 0x8000
                    exp = math.floor(b)
                    exact = Fraction(a) * Fraction(2) ** exp
                    return self._fraction_to_h_bits(
                        exact, neg_zero=bool(a_bits & 0x8000),
                        mode=er)
                if op == 0x2D:
                    a = self._lanes(self._evex_src1(ctx, 128), 128,
                                    16)[0]
                    self._evex_scalar_dest16(
                        ctx, scalef(a, src2_lanes(128)[0]))
                else:
                    set_packed([scalef(x, y) for x, y in
                                zip(src1_lanes(), src2_lanes())])
                return True
            return False
        # ---------------- map 3A ----------------
        if map_ == 0x3A:
            if op in (0x52, 0x53) and pp == 0 and not w:
                imm = self._fetch1()      # vminmaxph / vminmaxsh
                if imm & 0xE0:
                    return False          # imm8[7:5] reserved
                if op == 0x53:
                    a = self._lanes(self._evex_src1(ctx, 128), 128,
                                    16)[0]
                    b = src2_lanes(128)[0] if is_reg else \
                        self._read_int(rmv, 2)
                    self._evex_scalar_dest16(ctx, self._minmax_bits(
                        a, b, 0x8000, 0x7C00, 0x0200, imm))
                else:
                    set_packed([self._minmax_bits(
                        x, y, 0x8000, 0x7C00, 0x0200, imm)
                        for x, y in zip(src1_lanes(), src2_lanes())])
                return True
            if op in (0x26, 0x27) and pp == 0 and not w:
                imm = self._fetch1()          # vgetmantph/sh
                if imm & 0xF0:
                    return False              # imm8[7:4] must be 0
                if op == 0x27:
                    self._evex_scalar_dest16(
                        ctx, self._h_getmant(src2_lanes(128)[0], imm))
                else:
                    set_packed([self._h_getmant(y, imm)
                                for y in src2_lanes()])
                return True
            if op in (0x56, 0x57) and pp == 0 and not w:
                imm = self._fetch1()          # vreduceph/sh
                if op == 0x57:
                    self._evex_scalar_dest16(
                        ctx, self._h_reduce(src2_lanes(128)[0], imm))
                else:
                    set_packed([self._h_reduce(y, imm)
                                for y in src2_lanes()])
                return True
            if op == 0xC2 and pp in (0, 2) and not w:
                imm = self._fetch1() & 31     # vcmpph / vcmpsh -> k
                if pp == 2:
                    a = self._h_to_float(self._lanes(
                        self._evex_src1(ctx, 128), 128, 16)[0])
                    b = self._h_to_float(src2_lanes(128)[0])
                    bits = 1 if self._cmp_pred(imm, a, b) else 0
                else:
                    bits = 0
                    for i, (x, y) in enumerate(
                            zip(src1_lanes(), src2_lanes())):
                        if self._cmp_pred(imm, self._h_to_float(x),
                                          self._h_to_float(y)):
                            bits |= 1 << i
                self._evex_set_dest_k(ctx, bits)
                return True
            if op in (0x08, 0x0A) and pp == 0 and not w:
                imm = self._fetch1()          # vrndscaleph/sh
                mode = imm & 3
                if imm & 4:
                    mode = 0                  # MXCSR (RN here)
                frac_bits = (imm >> 4) & 0xF

                def rnd(h):
                    if self._h_is_nan(h):
                        return h | 0x0200
                    x = self._h_to_float(h)
                    if math.isinf(x) or x == 0:
                        return h
                    scaled = Fraction(x) * (1 << frac_bits)
                    if mode == 0:
                        r = round(scaled)
                    elif mode == 1:
                        r = math.floor(scaled)
                    elif mode == 2:
                        r = math.ceil(scaled)
                    else:
                        r = int(scaled)
                    exact = Fraction(r, 1 << frac_bits)
                    return self._fraction_to_h_bits(
                        exact, neg_zero=bool(h & 0x8000))
                if op == 0x0A:
                    self._evex_scalar_dest16(
                        ctx, rnd(src2_lanes(128)[0]))
                else:
                    set_packed([rnd(y) for y in src2_lanes()])
                return True
            if op in (0x66, 0x67) and pp == 0 and not w:
                imm = self._fetch1()          # vfpclassph/sh -> k
                def fpclass(h):
                    # imm8 class bits (verified against native
                    # vfpclassps): 01 QNaN, 02 +0, 04 -0, 08 +inf,
                    # 10 -inf, 20 subnormal, 40 negative finite,
                    # 80 SNaN.  Positive finite normals match none.
                    sign = bool(h & 0x8000)
                    exp = (h >> 10) & 0x1F
                    frac = h & 0x3FF
                    cls = 0
                    if exp == 0x1F and frac:
                        cls = 0x01 if frac & 0x200 else 0x80
                    elif exp == 0x1F:
                        cls = 0x10 if sign else 0x08
                    elif exp == 0 and frac == 0:
                        cls = 0x04 if sign else 0x02
                    else:
                        if exp == 0:
                            cls |= 0x20
                        if sign:
                            cls |= 0x40
                    return 1 if imm & cls else 0
                if op == 0x67:
                    bits = fpclass(src2_lanes(128)[0])
                else:
                    bits = 0
                    for i, y in enumerate(src2_lanes()):
                        bits |= fpclass(y) << i
                self._evex_set_dest_k(ctx, bits)
                return True
            return False
        return False

    def _evex_gather(self, ctx, op):
        # 66 0F38 90 vpgatherdd/dq, 91 vpgatherqd/qq, 92 vgatherdps/dpd,
        # 93 vgatherqps/qpd; writemask aaa selects elements (fault
        # suppression for masked-off lanes), dest lanes merge.
        if ctx["prefix"] != 0x66 or ctx["vsib"] is None:
            return False
        width, w = ctx["width"], ctx["w"]
        base, index_reg, scale = ctx["vsib"]
        index_bits = 64 if op in (0x91, 0x93) else 32
        elem_bits = 64 if w else 32
        count = width // max(index_bits, elem_bits)
        indices = self._lanes(self._zmm[index_reg] & ((1 << width) - 1),
                              width, index_bits, signed=True)
        out = self._lanes(self._evex_dest_old(ctx), width, elem_bits)
        for i in range(count):
            if ctx["mask"] and not (self.k[ctx["mask"]] >> i) & 1:
                if ctx["zeroing"]:
                    out[i] = 0
                continue
            addr = (base + indices[i] * scale) & MASK64
            out[i] = self._read_int(addr, elem_bits // 8)
        result = self._pack_lanes(out, elem_bits, width)
        saved_mask = ctx["mask"]
        ctx["mask"] = 0
        self._evex_set_dest(ctx, result, elem_bits)
        ctx["mask"] = saved_mask
        return True

    def _evex_scatter(self, ctx, op):
        # 66 0F38 A0 vpscatterdd/dq, A1 vpscatterqd/qq,
        # A2 vscatterdps/dpd, A3 vscatterqps/qpd.  The ModRM reg field
        # is the source vector, VSIB gives the addresses, writemask aaa
        # selects elements (masked-off lanes fault-suppressed).  With
        # duplicate addresses the hardware order is unspecified; this
        # interpreter writes in lane order, so the last lane wins.
        if ctx["prefix"] != 0x66 or ctx["vsib"] is None:
            return False
        width, w = ctx["width"], ctx["w"]
        base, index_reg, scale = ctx["vsib"]
        index_bits = 64 if op in (0xA1, 0xA3) else 32
        elem_bits = 64 if w else 32
        count = width // max(index_bits, elem_bits)
        indices = self._lanes(self._zmm[index_reg] & ((1 << width) - 1),
                              width, index_bits, signed=True)
        values = self._lanes(self._zmm[ctx["ridx"]] & ((1 << width) - 1),
                             width, elem_bits)
        for i in range(count):
            if ctx["mask"] and not (self.k[ctx["mask"]] >> i) & 1:
                continue
            addr = (base + indices[i] * scale) & MASK64
            self._write_int(addr, values[i], elem_bits // 8)
        return True

    # ---- VNNI / BF16 shared cores (EVEX and VEX forms) -----------------
    @staticmethod
    def _vnni_dot(acc, src1, src2, width, kind, saturate):
        """kind: 'busd' u8*s8, 'bssd' s8*s8, 'bsud' s8*u8,
        'buud' u8*u8, 'wssd' s16*s16; result accumulates into acc
        dwords (saturating to int32 when saturate)."""
        out = []
        accs = X86Min._lanes(acc, width, 32, signed=True)
        if kind == "wssd":
            a = X86Min._lanes(src1, width, 16, signed=True)
            b = X86Min._lanes(src2, width, 16, signed=True)
            groups = [(a[2 * i] * b[2 * i] + a[2 * i + 1] * b[2 * i + 1])
                      for i in range(width // 32)]
        else:
            a_signed = kind in ("bssd", "bsud")
            b_signed = kind in ("busd", "bssd")
            a = X86Min._lanes(src1, width, 8, signed=a_signed)
            b = X86Min._lanes(src2, width, 8, signed=b_signed)
            groups = [sum(a[4 * i + j] * b[4 * i + j] for j in range(4))
                      for i in range(width // 32)]
        for total, dot in zip(accs, groups):
            v = total + dot
            if saturate:
                v = max(-(1 << 31), min((1 << 31) - 1, v))
            out.append(v)
        return X86Min._pack_lanes(out, 32, width)

    @staticmethod
    def _f32_to_bf16(bits):
        """Round-to-nearest-even f32 bits -> bf16 bits.  NaN keeps its
        payload top bits and is quieted."""
        if (bits & 0x7F800000) == 0x7F800000 and (bits & 0x007FFFFF):
            return ((bits >> 16) | 0x0040) & 0xFFFF
        rounded = bits + 0x7FFF + ((bits >> 16) & 1)
        return (rounded >> 16) & 0xFFFF

    @staticmethod
    def _bf16_dot(acc, src1, src2, width):
        """vdpbf16ps: acc f32 += bf16 pair products, single rounding
        via exact Fraction arithmetic (bf16 values are exact)."""
        from fractions import Fraction
        out = []
        accs = X86Min._fp_unpack(acc, width, False)
        a = X86Min._lanes(src1, width, 16)
        b = X86Min._lanes(src2, width, 16)
        for i, total in enumerate(accs):
            exact = Fraction(total) if math.isfinite(total) else None
            for j in (2 * i, 2 * i + 1):
                fa = struct.unpack(
                    "<f", struct.pack("<I", a[j] << 16))[0]
                fb = struct.unpack(
                    "<f", struct.pack("<I", b[j] << 16))[0]
                if exact is None or not (math.isfinite(fa)
                                         and math.isfinite(fb)):
                    total = total + fa * fb
                    exact = None
                else:
                    exact += Fraction(fa) * Fraction(fb)
            out.append(X86Min._fraction_to_f32(exact)
                       if exact is not None else total)
        return X86Min._fp_pack(out, width, False)

    def _evex_0f(self, ctx, op, fp_lanes, lane_op):
        prefix, width, w = ctx["prefix"], ctx["width"], ctx["w"]
        is_reg, rmv = ctx["rm"]
        pd = bool(w)
        # moves
        if op in (0x10, 0x11, 0x28, 0x29, 0x6F, 0x7F, 0x2B, 0xE7):
            scalar = op in (0x10, 0x11) and prefix in (0xF2, 0xF3)
            load = op in (0x10, 0x28, 0x6F)
            if scalar:
                spd = prefix == 0xF2
                size = 8 if spd else 4
                if load:
                    if is_reg:
                        low = self._zmm[rmv] & ((1 << (size * 8)) - 1)
                        self._evex_scalar_dest(ctx, low, spd)
                    else:
                        self._evex_scalar_dest(
                            ctx, self._read_int(rmv, size), spd)
                else:
                    low = self._zmm[ctx["ridx"]] & ((1 << (size * 8)) - 1)
                    if is_reg:
                        base = self._evex_src1(ctx, 128)
                        merged = (base & ~((1 << (size * 8)) - 1)) | low
                        self._zmm[rmv] = merged & ((1 << 128) - 1)
                    else:
                        self._write_int(rmv, low, size)
                return True
            lane = 64 if pd else 32
            if load:
                self._evex_set_dest(ctx, self._evex_src2(ctx), lane)
            else:
                val = self._zmm[ctx["ridx"]] & ((1 << width) - 1)
                if is_reg:
                    # store to register: writemask applies to rm dest
                    if ctx["mask"]:
                        old = self._zmm[rmv] & ((1 << width) - 1)
                        out = 0
                        for i in range(width // lane):
                            lm = ((1 << lane) - 1) << (i * lane)
                            if (self.k[ctx["mask"]] >> i) & 1:
                                out |= val & lm
                            elif not ctx["zeroing"]:
                                out |= old & lm
                        val = out
                    self._zmm[rmv] = val
                elif ctx["mask"]:
                    for i in range(width // lane):
                        if (self.k[ctx["mask"]] >> i) & 1:
                            self._write_int(
                                rmv + i * (lane // 8),
                                (val >> (i * lane)) & ((1 << lane) - 1),
                                lane // 8)
                else:
                    self._write_int(rmv, val, width // 8)
            return True
        if op == 0x2A and prefix in (0xF2, 0xF3):   # vcvtsi2ss/sd
            spd = prefix == 0xF2
            size = 8 if w else 4
            src = self._get_reg(rmv, size, True) if is_reg \
                else self._read_int(rmv, size)
            er = ctx.get("er") or 0
            if er:
                from fractions import Fraction
                val = self._fp_round_exact(
                    Fraction(_sext(src, size * 8)), spd, er)
            else:
                val = float(_sext(src, size * 8))
            self._evex_scalar_dest(
                ctx, self._f64_bits(val) if spd else self._f32_bits(val),
                spd)
            return True
        if op in (0x2C, 0x2D) and prefix in (0xF2, 0xF3):
            spd = prefix == 0xF2                  # vcvtt/cvt ss/sd -> si
            val = self._fp_unpack(self._evex_src2(ctx, 128), 128, spd)[0]
            size = 8 if w else 4
            if math.isnan(val) or math.isinf(val):
                result = 1 << (size * 8 - 1)
            else:
                result = int(val) if op == 0x2C else \
                    self._round_to_int_mode(val, ctx.get("er") or 0)
                lo = -(1 << (size * 8 - 1))
                if not lo <= result <= -lo - 1:
                    result = lo
            self._set_reg(ctx["ridx"], result, size, True)
            return True
        if op in (0x2E, 0x2F) and prefix in (0x66, 0):
            spd = prefix == 0x66                  # vucomiss/comiss (+pd)
            a = self._fp_unpack(self._zmm[ctx["ridx"]] & ((1 << 128) - 1),
                                128, spd)[0]
            b = self._fp_unpack(self._evex_src2(ctx, 128), 128, spd)[0]
            self.of = self.sf = self.af = False
            if math.isnan(a) or math.isnan(b):
                self.zf = self.pf = self.cf = True
            elif a > b:
                self.zf = self.pf = self.cf = False
            elif a < b:
                self.zf = self.pf = False
                self.cf = True
            else:
                self.zf = True
                self.pf = self.cf = False
            return True
        if op in (0x12, 0x16) and prefix in (0xF2, 0xF3):
            # vmovsldup (F3 12) / vmovshdup (F3 16) / vmovddup
            # (F2 12, W selects pd element duplication)
            if op == 0x16 and prefix == 0xF2:
                return False
            if prefix == 0xF2:                # vmovddup (W=1 only)
                if not w:
                    return False
                vals = fp_lanes(self._evex_src2(ctx), True)
                out = []
                for half in range(width // 128):
                    out += [vals[half * 2], vals[half * 2]]
                self._evex_set_dest(
                    ctx, self._fp_pack(out, width, True), 64)
                return True
            if w:
                return False                  # sldup/shdup are W=0
            vals = fp_lanes(self._evex_src2(ctx), False)
            pick = (0, 0, 2, 2) if op == 0x12 else (1, 1, 3, 3)
            out = []
            for half in range(width // 128):
                out += [vals[half * 4 + i] for i in pick]
            self._evex_set_dest(ctx, self._fp_pack(out, width, False),
                                32)
            return True
        if op == 0x7B and prefix in (0xF2, 0xF3):
            spd = prefix == 0xF2              # vcvtusi2ss/sd
            size = 8 if w else 4
            src = self._get_reg(rmv, size, True) if is_reg \
                else self._read_int(rmv, size)
            from fractions import Fraction
            val = self._fp_round_exact(
                Fraction(src), spd, ctx.get("er") or 0)
            self._evex_scalar_dest(
                ctx, self._f64_bits(val) if spd
                else self._f32_bits(val), spd)
            return True
        if op in (0x78, 0x79) and prefix in (0xF2, 0xF3):
            spd = prefix == 0xF2              # vcvtt/cvt ss/sd -> usi
            val = self._fp_unpack(self._evex_src2(ctx, 128), 128,
                                  spd)[0]
            size = 8 if w else 4
            result = self._fp_to_int_bits(
                val, ctx.get("er") or 0, op == 0x78, size * 8,
                signed=False)
            self._set_reg(ctx["ridx"], result, size, True)
            return True
        if 0x51 <= op <= 0x5F or op in (0xE6, 0x78, 0x79, 0x7A,
                                        0x7B):
            return self._evex_fp(ctx, op, fp_lanes)
        if op in (0x14, 0x15) and prefix in (0, 0x66):   # vunpckl/h
            fpd = prefix == 0x66
            a = fp_lanes(self._evex_src1(ctx), fpd)
            b = fp_lanes(self._evex_src2(ctx), fpd)
            lane_n = 2 if fpd else 4
            out = []
            for half in range(width // 128):
                base = half * lane_n
                seg = slice(base, base + lane_n // 2) if op == 0x14 \
                    else slice(base + lane_n // 2, base + lane_n)
                for x, y in zip(a[seg], b[seg]):
                    out += [x, y]
            self._evex_set_dest(ctx, self._fp_pack(out, width, fpd),
                                64 if fpd else 32)
            return True
        if op == 0xC2:                            # vcmpps/pd/ss/sd imm -> k
            imm = self._fetch1() & 31
            scalar = prefix in (0xF2, 0xF3)
            fpd = prefix in (0x66, 0xF2)
            a = fp_lanes(self._evex_src1(ctx), fpd)
            b = fp_lanes(self._evex_src2(ctx), fpd)
            bits = 0
            for i, (x, y) in enumerate(zip(a, b)):
                if self._cmp_pred(imm, x, y):
                    bits |= 1 << i
            if scalar:
                bits &= 1
            self._evex_set_dest_k(ctx, bits)
            return True
        if op == 0xC6 and prefix in (0, 0x66):    # vshufps/pd imm
            imm = self._fetch1()
            fpd = prefix == 0x66
            a = fp_lanes(self._evex_src1(ctx), fpd)
            b = fp_lanes(self._evex_src2(ctx), fpd)
            out = []
            if fpd:
                for half in range(width // 128):
                    out += [a[half * 2 + (imm & 1)],
                            b[half * 2 + ((imm >> 1) & 1)]]
            else:
                for half in range(width // 128):
                    base = half * 4
                    out += [a[base + (imm & 3)], a[base + ((imm >> 2) & 3)],
                            b[base + ((imm >> 4) & 3)],
                            b[base + ((imm >> 6) & 3)]]
            self._evex_set_dest(ctx, self._fp_pack(out, width, fpd),
                                64 if fpd else 32)
            return True
        if op == 0x70:                            # vpshufd/hw/lw imm
            imm = self._fetch1()
            src = self._evex_src2(ctx)
            if prefix == 0x66:
                lanes = self._lanes(src, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [lanes[base + ((imm >> (i * 2)) & 3)]
                            for i in range(4)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 32, width), 32)
            elif prefix in (0xF2, 0xF3):
                lanes = self._lanes(src, width, 16)
                out = list(lanes)
                for half in range(width // 128):
                    base = half * 8 + (4 if prefix == 0xF3 else 0)
                    for i in range(4):
                        out[base + i] = lanes[base + ((imm >> (i * 2)) & 3)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 16, width), 16)
            else:
                return False
            return True
        if op in (0x71, 0x72, 0x73):              # packed shift imm groups
            imm = self._fetch1()
            digit = ctx["ridx"] & 7
            lane = {0x71: 16, 0x72: 32, 0x73: 64}[op]
            src = self._evex_src2(ctx)
            # vprold/q (66 0F72 /1, W=d/q) and vprord/q (66 0F72
            # /0) use the reg field as digit and vvvv as dest.
            if digit in (0, 1) and prefix == 0x66 and op == 0x72:
                lane = 64 if w else 32
                vals = self._lanes(src, width, lane)
                count = imm & (lane - 1)
                out = []
                for v in vals:
                    if digit == 1:
                        out.append(((v << count) |
                                    (v >> ((lane - count) % lane)))
                                   & ((1 << lane) - 1) if count else v)
                    else:
                        out.append(((v >> count) |
                                    (v << ((lane - count) % lane)))
                                   & ((1 << lane) - 1) if count else v)
                saved = ctx["ridx"]
                ctx["ridx"] = ctx["src1"]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
                ctx["ridx"] = saved
                return True
            if prefix != 0x66:
                return False
            if op == 0x73 and digit in (3, 7):    # vpsrldq/vpslldq
                out = 0
                for half in range(width // 128):
                    chunk = (src >> (half * 128)) & ((1 << 128) - 1)
                    if imm >= 16:
                        chunk = 0
                    elif digit == 3:
                        chunk >>= imm * 8
                    else:
                        chunk = (chunk << (imm * 8)) & ((1 << 128) - 1)
                    out |= chunk << (half * 128)
                result = out
            elif digit in (2, 4, 6):
                vals = self._lanes(src, width, lane, signed=(digit == 4))
                out = []
                for v in vals:
                    if digit == 2:
                        out.append(0 if imm >= lane else
                                   (v & ((1 << lane) - 1)) >> imm)
                    elif digit == 4:
                        out.append(v >> min(imm, lane - 1))
                    else:
                        out.append(0 if imm >= lane else v << imm)
                result = self._pack_lanes(out, lane, width)
            else:
                return False
            saved = ctx["ridx"]
            ctx["ridx"] = ctx["src1"]
            self._evex_set_dest(ctx, result, lane)
            ctx["ridx"] = saved
            return True
        if op == 0x6E and prefix == 0x66:         # vmovd/q xmm, r/m
            size = 8 if w else 4
            src = self._get_reg(rmv, size, True) if is_reg \
                else self._read_int(rmv, size)
            self._zmm[ctx["ridx"]] = src
            return True
        if op == 0x7E and prefix == 0x66:         # vmovd/q r/m, xmm
            size = 8 if w else 4
            low = self._zmm[ctx["ridx"]] & ((1 << (size * 8)) - 1)
            if is_reg:
                self._set_reg(rmv, low, size, True)
            else:
                self._write_int(rmv, low, size)
            return True
        if op == 0x7E and prefix == 0xF3:         # vmovq xmm, r/m64
            src = self._zmm[rmv] & MASK64 if is_reg \
                else self._read_int(rmv, 8)
            self._zmm[ctx["ridx"]] = src
            return True
        if op == 0xD6 and prefix == 0x66:         # vmovq r/m64, xmm
            low = self._zmm[ctx["ridx"]] & MASK64
            if is_reg:
                self._zmm[rmv] = low
            else:
                self._write_int(rmv, low, 8)
            return True
        # packed integer (66 prefix; compares write k)
        if prefix == 0x66:
            return self._evex_packed_int(ctx, op, lane_op)
        return False

    # Packed integer<->FP converts (map 0F), keyed (op, pp, W):
    # (kind, src_lane, dst_lane, signed, trunc, width_role).
    # kind i2f: integer lanes -> FP lanes (dst 32=ps, 64=pd);
    # kind f2i: FP lanes (src 32=ps, 64=pd) -> integer lanes.
    # width_role: LL width is both operands ("same"), the dest
    # ("dest_double": source half as wide) or the source
    # ("dest_half": dest half as wide).  Encodings clang-verified;
    # combinations absent here are #UD / outside the subset.
    _EVEX_CONVERTS = {
        (0x5B, 0, 0): ("i2f", 32, 32, True, False, "same"),
        (0x5B, 0, 1): ("i2f", 64, 32, True, False, "dest_half"),
        (0xE6, 2, 0): ("i2f", 32, 64, True, False, "dest_double"),
        (0xE6, 2, 1): ("i2f", 64, 64, True, False, "same"),
        (0x7A, 3, 0): ("i2f", 32, 32, False, False, "same"),
        (0x7A, 2, 0): ("i2f", 32, 64, False, False, "dest_double"),
        (0x7A, 3, 1): ("i2f", 64, 32, False, False, "dest_half"),
        (0x7A, 2, 1): ("i2f", 64, 64, False, False, "same"),
        (0x5B, 1, 0): ("f2i", 32, 32, True, False, "same"),
        (0x5B, 2, 0): ("f2i", 32, 32, True, True, "same"),
        (0xE6, 3, 1): ("f2i", 64, 32, True, False, "dest_half"),
        (0xE6, 1, 1): ("f2i", 64, 32, True, True, "dest_half"),
        (0x79, 0, 0): ("f2i", 32, 32, False, False, "same"),
        (0x78, 0, 0): ("f2i", 32, 32, False, True, "same"),
        (0x79, 0, 1): ("f2i", 64, 32, False, False, "dest_half"),
        (0x78, 0, 1): ("f2i", 64, 32, False, True, "dest_half"),
        (0x7B, 1, 0): ("f2i", 32, 64, True, False, "dest_double"),
        (0x7A, 1, 0): ("f2i", 32, 64, True, True, "dest_double"),
        (0x7B, 1, 1): ("f2i", 64, 64, True, False, "same"),
        (0x7A, 1, 1): ("f2i", 64, 64, True, True, "same"),
        (0x79, 1, 0): ("f2i", 32, 64, False, False, "dest_double"),
        (0x78, 1, 0): ("f2i", 32, 64, False, True, "dest_double"),
        (0x79, 1, 1): ("f2i", 64, 64, False, False, "same"),
        (0x78, 1, 1): ("f2i", 64, 64, False, True, "same"),
    }

    def _evex_convert(self, ctx, op):
        """vcvt(t)(u)dq/qq<->ps/pd family: exact single rounding
        (Fraction) under the embedded-rounding mode (RN when no
        ER/SAE), writemask per dest lane, embedded broadcast of
        the source element.  False for absent (op, pp, W)."""
        from fractions import Fraction
        spec = self._EVEX_CONVERTS.get((op, ctx["pp"], ctx["w"]))
        if spec is None:
            return False
        kind, src_lane, dst_lane, signed, trunc, role = spec
        width, er = ctx["width"], ctx.get("er") or 0
        src_width = width // 2 if role == "dest_double" else width
        dst_width = width // 2 if role == "dest_half" else width
        if kind == "i2f":
            ints = self._lanes(self._evex_src2(ctx, src_width),
                               src_width, src_lane, signed=signed)
            exp_bits, frac_bits = (11, 52) if dst_lane == 64 \
                else (8, 23)
            out = [self._round_fraction_to_bits(
                Fraction(v), exp_bits, frac_bits, er) for v in ints]
        else:
            vals = self._fp_unpack(self._evex_src2(ctx, src_width),
                                   src_width, src_lane == 64)
            out = [self._fp_to_int_bits(v, er, trunc, dst_lane,
                                        signed) for v in vals]
        self._evex_set_dest(
            ctx, self._pack_lanes(out, dst_lane, dst_width),
            dst_lane, width=dst_width)
        return True

    def _evex_fp(self, ctx, op, fp_lanes):
        prefix, width, w = ctx["prefix"], ctx["width"], ctx["w"]
        if op in (0x5B, 0xE6, 0x78, 0x79, 0x7A, 0x7B):
            return self._evex_convert(ctx, op)
        if op in (0x54, 0x55, 0x56, 0x57):        # vand/andn/or/xor ps/pd
            if prefix not in (0, 0x66):
                return False
            a, b = self._evex_src1(ctx), self._evex_src2(ctx)
            result = {0x54: a & b, 0x55: ~a & b, 0x56: a | b,
                      0x57: a ^ b}[op]
            self._evex_set_dest(ctx, result, 64 if w else 32)
            return True
        if op == 0x5A:                            # converts
            if prefix == 0:                       # vcvtps2pd
                vals = self._fp_unpack(self._evex_src2(ctx, width // 2),
                                       width // 2, False)
                self._evex_set_dest(ctx, self._fp_pack(vals, width, True),
                                    64)
            elif prefix == 0x66:                  # vcvtpd2ps
                vals = fp_lanes(self._evex_src2(ctx), True)
                er = ctx.get("er") or 0
                if er:
                    from fractions import Fraction
                    vals = [self._fraction_to_f32(
                        Fraction(v), er,
                        neg_zero=math.copysign(1.0, v) < 0)
                        if math.isfinite(v) else v for v in vals]
                out_w = width // 2
                self._evex_set_dest(
                    ctx, self._fp_pack(vals, out_w, False), 32,
                    width=out_w)
            elif prefix == 0xF3:                  # vcvtss2sd
                val = self._fp_unpack(self._evex_src2(ctx, 128), 128,
                                      False)[0]
                self._evex_scalar_dest(ctx, self._f64_bits(val), True)
            else:                                 # vcvtsd2ss
                val = self._fp_unpack(self._evex_src2(ctx, 128), 128,
                                      True)[0]
                er = ctx.get("er") or 0
                if er and math.isfinite(val):
                    from fractions import Fraction
                    val = self._fraction_to_f32(
                        Fraction(val), er,
                        neg_zero=math.copysign(1.0, val) < 0)
                self._evex_scalar_dest(ctx, self._f32_bits(val), False)
            return True
        if op in (0x52, 0x53):                    # vrsqrt14/vrcp14 ps/ss
            if prefix not in (0, 0xF3):
                return False
            scalar = prefix == 0xF3
            vals = fp_lanes(self._evex_src2(ctx), False)
            out = []
            for y in vals:
                if op == 0x52:
                    r = 1.0 / math.sqrt(y) if y > 0 else \
                        (float("inf") if y == 0 else float("nan"))
                else:
                    r = 1.0 / y if y != 0 else \
                        math.copysign(float("inf"), y)
                out.append(r)
            result = self._fp_pack(out, width, False)
            if scalar:
                self._evex_scalar_dest(ctx, result & 0xFFFFFFFF, False)
            else:
                self._evex_set_dest(ctx, result, 32)
            return True
        pd = prefix in (0x66, 0xF2)
        scalar = prefix in (0xF2, 0xF3)
        if op not in (0x51, 0x58, 0x59, 0x5C, 0x5D, 0x5E, 0x5F):
            return False
        a = fp_lanes(self._evex_src1(ctx), pd)
        b = fp_lanes(self._evex_src2(ctx), pd)
        er = ctx.get("er") or 0
        if er and op in (0x51, 0x58, 0x59, 0x5C, 0x5E):
            names = {0x58: "add", 0x59: "mul", 0x5C: "sub",
                     0x5E: "div"}
            if op == 0x51:
                out = [self._fp_sqrt_lane(y, pd, er) for y in b]
            else:
                out = [self._fp_arith_lane(names[op], x, y, pd, er)
                       for x, y in zip(a, b)]
            result = self._fp_pack(out, width, pd)
            if scalar:
                lane = 64 if pd else 32
                self._evex_scalar_dest(
                    ctx, result & ((1 << lane) - 1), pd)
            else:
                self._evex_set_dest(ctx, result, 64 if pd else 32)
            return True
        out = []
        for x, y in zip(a, b):
            if op == 0x51:
                r = math.sqrt(y) if y >= 0 else float("nan")
            elif op == 0x58:
                r = x + y
            elif op == 0x59:
                r = x * y
            elif op == 0x5C:
                r = x - y
            elif op == 0x5D:
                r = x if x < y else y
                if math.isnan(x) or math.isnan(y):
                    r = y
            elif op == 0x5E:
                if y == 0:
                    r = float("nan") if x == 0 else \
                        math.copysign(float("inf"), x) * \
                        math.copysign(1.0, y)
                else:
                    r = x / y
            else:
                r = x if x > y else y
                if math.isnan(x) or math.isnan(y):
                    r = y
            out.append(r)
        result = self._fp_pack(out, width, pd)
        if scalar:
            lane = 64 if pd else 32
            self._evex_scalar_dest(ctx, result & ((1 << lane) - 1), pd)
        else:
            self._evex_set_dest(ctx, result, 64 if pd else 32)
        return True

    def _evex_packed_int(self, ctx, op, lane_op):
        width, w = ctx["width"], ctx["w"]
        a, b = self._evex_src1(ctx), self._evex_src2(ctx)

        def sat(v, lane, signed):
            if signed:
                return max(-(1 << (lane - 1)),
                           min((1 << (lane - 1)) - 1, v))
            return max(0, min((1 << lane) - 1, v))
        # compares to k: vpcmpeq b/w/d/q, vpcmpgt b/w/d/q
        cmp_map = {0x74: (8, "eq"), 0x75: (16, "eq"), 0x76: (32, "eq"),
                   0x64: (8, "gt"), 0x65: (16, "gt"), 0x66: (32, "gt")}
        if op in cmp_map or (op in (0x29, 0x37)):
            lane, kind = cmp_map.get(op, (64, "eq" if op == 0x29 else "gt"))
            av = self._lanes(a, width, lane, signed=True)
            bv = self._lanes(b, width, lane, signed=True)
            bits = 0
            for i, (x, y) in enumerate(zip(av, bv)):
                if (x == y) if kind == "eq" else (x > y):
                    bits |= 1 << i
            self._evex_set_dest_k(ctx, bits)
            return True
        simple = {
            0xDB: (64 if w else 32, lambda: a & b),
            0xDF: (64 if w else 32, lambda: ~a & b),
            0xEB: (64 if w else 32, lambda: a | b),
            0xEF: (64 if w else 32, lambda: a ^ b),
            0xFC: (8, lambda: lane_op(8, lambda x, y: x + y)),
            0xFD: (16, lambda: lane_op(16, lambda x, y: x + y)),
            0xFE: (32, lambda: lane_op(32, lambda x, y: x + y)),
            0xD4: (64, lambda: lane_op(64, lambda x, y: x + y)),
            0xF8: (8, lambda: lane_op(8, lambda x, y: x - y)),
            0xF9: (16, lambda: lane_op(16, lambda x, y: x - y)),
            0xFA: (32, lambda: lane_op(32, lambda x, y: x - y)),
            0xFB: (64, lambda: lane_op(64, lambda x, y: x - y)),
            0xEC: (8, lambda: lane_op(8, lambda x, y: sat(x + y, 8, True), True)),
            0xED: (16, lambda: lane_op(16, lambda x, y: sat(x + y, 16, True), True)),
            0xDC: (8, lambda: lane_op(8, lambda x, y: sat(x + y, 8, False))),
            0xDD: (16, lambda: lane_op(16, lambda x, y: sat(x + y, 16, False))),
            0xE8: (8, lambda: lane_op(8, lambda x, y: sat(x - y, 8, True), True)),
            0xE9: (16, lambda: lane_op(16, lambda x, y: sat(x - y, 16, True), True)),
            0xD8: (8, lambda: lane_op(8, lambda x, y: sat(x - y, 8, False))),
            0xD9: (16, lambda: lane_op(16, lambda x, y: sat(x - y, 16, False))),
            0xD5: (16, lambda: lane_op(16, lambda x, y: (x * y) & 0xFFFF, True)),
            0xE5: (16, lambda: lane_op(16, lambda x, y: (x * y) >> 16, True)),
            0xE4: (16, lambda: lane_op(16, lambda x, y: (x * y) >> 16)),
            0xE0: (8, lambda: lane_op(8, lambda x, y: (x + y + 1) >> 1)),
            0xE3: (16, lambda: lane_op(16, lambda x, y: (x + y + 1) >> 1)),
            0xDA: (8, lambda: lane_op(8, min)),
            0xDE: (8, lambda: lane_op(8, max)),
            0xEA: (16, lambda: lane_op(16, min, True)),
            0xEE: (16, lambda: lane_op(16, max, True)),
        }
        if op in simple:
            lane, fn = simple[op]
            self._evex_set_dest(ctx, fn(), lane)
            return True
        if op in (0x60, 0x61, 0x62, 0x6C, 0x68, 0x69, 0x6A, 0x6D):
            lane = {0x60: 8, 0x61: 16, 0x62: 32, 0x6C: 64,
                    0x68: 8, 0x69: 16, 0x6A: 32, 0x6D: 64}[op]
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            per = 128 // lane
            out = []
            for base in range(0, width // lane, per):
                seg = slice(base, base + per // 2) if op in (
                    0x60, 0x61, 0x62, 0x6C) else slice(
                    base + per // 2, base + per)
                for x, y in zip(av[seg], bv[seg]):
                    out += [x, y]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x63, 0x67, 0x6B):              # vpacksswb/uswb/ssdw
            src_lane = 32 if op == 0x6B else 16
            dst_lane = src_lane // 2
            out = []
            for base in range(0, width, 128):
                for val in (a, b):
                    part = (val >> base) & ((1 << 128) - 1)
                    lanes = self._lanes(part, 128, src_lane, signed=True)
                    out += [sat(v, dst_lane, op != 0x67) for v in lanes]
            self._evex_set_dest(
                ctx, self._pack_lanes(out, dst_lane, width), dst_lane)
            return True
        if op in (0xD1, 0xD2, 0xD3, 0xE1, 0xE2, 0xF1, 0xF2, 0xF3):
            lane = {0xD1: 16, 0xD2: 32, 0xD3: 64, 0xE1: 16, 0xE2: 32,
                    0xF1: 16, 0xF2: 32, 0xF3: 64}[op]
            count = b & MASK64
            signed = op in (0xE1, 0xE2)
            vals = self._lanes(a, width, lane, signed)
            out = []
            for v in vals:
                if op in (0xD1, 0xD2, 0xD3):
                    out.append(0 if count >= lane else
                               (v & ((1 << lane) - 1)) >> count)
                elif signed:
                    out.append(v >> min(count, lane - 1))
                else:
                    out.append(0 if count >= lane else v << count)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op == 0xF4:                            # vpmuludq
            av = self._lanes(a, width, 32)
            bv = self._lanes(b, width, 32)
            out = [av[i] * bv[i] for i in range(0, len(av), 2)]
            self._evex_set_dest(ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op == 0xF5:                            # vpmaddwd
            av = self._lanes(a, width, 16, signed=True)
            bv = self._lanes(b, width, 16, signed=True)
            out = [av[i] * bv[i] + av[i + 1] * bv[i + 1]
                   for i in range(0, len(av), 2)]
            self._evex_set_dest(ctx, self._pack_lanes(out, 32, width), 32)
            return True
        if op == 0xF6:                            # vpsadbw
            av = self._lanes(a, width, 8)
            bv = self._lanes(b, width, 8)
            out = []
            for base in range(0, len(av), 8):
                out.append(sum(abs(av[base + i] - bv[base + i])
                               for i in range(8)))
                out += [0, 0, 0]
            self._evex_set_dest(ctx, self._pack_lanes(out, 16, width), 16)
            return True
        return False

    def _evex_38(self, ctx, op, fp_lanes, lane_op):
        prefix, width, w = ctx["prefix"], ctx["width"], ctx["w"]
        is_reg, rmv = ctx["rm"]
        # FMA
        if prefix == 0x66 and 0x96 <= op <= 0xBF and (op & 0x0F) >= 0x6:
            pd = bool(w)
            scalar = (op & 0x0F) in (0x9, 0xB, 0xD, 0xF)
            dest = fp_lanes(self._evex_dest_old(ctx), pd)
            s1 = fp_lanes(self._evex_src1(ctx), pd)
            s2 = fp_lanes(self._evex_src2(ctx), pd)
            out = self._fma_exec(op, dest, s1, s2, pd, scalar,
                                 ctx.get("er") or 0)
            if out is None:
                return False
            result = self._fp_pack(out, width, pd)
            if scalar:
                lane = 64 if pd else 32
                self._evex_scalar_dest(ctx, result & ((1 << lane) - 1), pd)
            else:
                self._evex_set_dest(ctx, result, 64 if pd else 32)
            return True
        # VAES 512/256/128
        if prefix == 0x66 and op in (0xDB, 0xDC, 0xDD, 0xDE, 0xDF):
            a, b = self._evex_src1(ctx), self._evex_src2(ctx)
            out = 0
            for base in range(0, width, 128):
                out |= self._aes_round(
                    (a >> base) & ((1 << 128) - 1),
                    (b >> base) & ((1 << 128) - 1), op) << base
            self._evex_set_dest(ctx, out, 32)
            return True
        # GFNI vgf2p8mulb (66 0F38 CF, W=0)
        if prefix == 0x66 and op == 0xCF and not w:
            result = self._gfni_exec(
                "mul", self._evex_src1(ctx), self._evex_src2(ctx), width)
            self._evex_set_dest(ctx, result, 8)
            return True
        if prefix == 0xF2 and op == 0x68:
            # vp2intersectd/q k+1, src1, src2/m/bcst: the ModRM
            # reg field names an even/odd k pair (low bit
            # dropped); bit i of the even k says src1 element i
            # occurs anywhere in src2, bit j of the odd k the
            # same for src2 element j.  EVEX.aaa/z must be 0
            # (no writemask); a reg field above k7 is #UD.
            if ctx["mask"] or ctx["zeroing"] or ctx["ridx"] > 7:
                return False
            lane = 64 if w else 32
            src1 = self._lanes(self._evex_src1(ctx), width, lane)
            src2 = self._lanes(self._evex_src2(ctx), width, lane)
            bits1 = bits2 = 0
            for i, x in enumerate(src1):
                for j, y in enumerate(src2):
                    if x == y:
                        bits1 |= 1 << i
                        bits2 |= 1 << j
            base = ctx["ridx"] & ~1
            self.k[base] = bits1
            self.k[base + 1] = bits2
            return True
        if op == 0xDA and prefix in (0xF2, 0xF3) and not w:
            # vsm4rnds4/vsm4key4 EVEX forms (AVX10-gated on
            # hardware; executed here, AVX10 itself stays
            # unadvertised): no writemask, zeroing or broadcast.
            if ctx["mask"] or ctx["zeroing"] or ctx["broadcast"]:
                return False
            result = self._sm4_exec(prefix == 0xF3,
                                    self._evex_src1(ctx),
                                    self._evex_src2(ctx), width)
            self._evex_set_dest(ctx, result, 32)
            return True
        if prefix != 0x66:
            # vpmov*2m / vpmovm2* / down-converts use F3 prefix
            if prefix == 0xF3 and op in (
                    0x10, 0x11, 0x12, 0x13, 0x14, 0x15,
                    0x20, 0x21, 0x22, 0x23, 0x24, 0x25,
                    0x28, 0x29, 0x30, 0x31, 0x32, 0x33,
                    0x34, 0x35, 0x38, 0x39):
                return self._evex_pmov(ctx, op)
            # VNNI-INT8: pp selects signedness (0 buud, F3 bsud,
            # F2 bssd); op 0x51 is the saturating form.  W must be 0.
            if op in (0x50, 0x51) and not w:
                kind = {0: "buud", 0xF3: "bsud", 0xF2: "bssd"}.get(prefix)
                if kind is None:
                    return False
                result = self._vnni_dot(
                    self._evex_dest_old(ctx), self._evex_src1(ctx),
                    self._evex_src2(ctx), width, kind, op == 0x51)
                self._evex_set_dest(ctx, result, 32)
                return True
            if prefix == 0xF3 and op == 0x52 and not w:   # vdpbf16ps
                result = self._bf16_dot(
                    self._evex_dest_old(ctx), self._evex_src1(ctx),
                    self._evex_src2(ctx), width)
                self._evex_set_dest(ctx, result, 32)
                return True
            if op == 0x72 and not w and prefix in (0xF3, 0xF2):
                if prefix == 0xF3:
                    # vcvtneps2bf16: LL gives the source width, the
                    # bf16 result is half as wide in the low half.
                    src = self._evex_src2(ctx)
                    vals = self._lanes(src, width, 32)
                    out = [self._f32_to_bf16(v) for v in vals]
                    self._evex_set_dest(
                        ctx, self._pack_lanes(out, 16, width // 2), 16,
                        width=width // 2)
                else:
                    # vcvtne2ps2bf16: src2 -> low half, src1 -> high.
                    lo = [self._f32_to_bf16(v) for v in
                          self._lanes(self._evex_src2(ctx), width, 32)]
                    hi = [self._f32_to_bf16(v) for v in
                          self._lanes(self._evex_src1(ctx), width, 32)]
                    self._evex_set_dest(
                        ctx, self._pack_lanes(lo + hi, 16, width), 16)
                return True
            if prefix == 0xF3 and op in (0x26, 0x27):
                # vptestnm b/w (26) and d/q (27) -> k
                lane = (16 if w else 8) if op == 0x26 \
                    else (64 if w else 32)
                a = self._lanes(self._evex_src1(ctx), width, lane)
                b = self._lanes(self._evex_src2(ctx), width, lane)
                bits = 0
                for i, (x, y) in enumerate(zip(a, b)):
                    if not (x & y):
                        bits |= 1 << i
                self._evex_set_dest_k(ctx, bits)
                return True
            return False
        # ---- compress / expand (dest/source roles swap for compress)
        if op in (0x62, 0x63, 0x88, 0x89, 0x8A, 0x8B):
            lane = (16 if w else 8) if op in (0x62, 0x63) \
                else (64 if w else 32)
            count = width // lane
            mask_bits = self.k[ctx["mask"]] if ctx["mask"] else \
                (1 << count) - 1
            if op in (0x63, 0x8A, 0x8B):         # compress: reg = src
                src = self._lanes(self._zmm[ctx["ridx"]]
                                  & ((1 << width) - 1), width, lane)
                packed = [src[i] for i in range(count)
                          if (mask_bits >> i) & 1]
                if is_reg:
                    self._zmm[rmv] = self._pack_lanes(packed, lane, width)
                else:
                    for i, v in enumerate(packed):
                        self._write_int(rmv + i * (lane // 8), v,
                                        lane // 8)
                return True
            # expand: masked dest lanes take sequential source elements
            need = bin(mask_bits & ((1 << count) - 1)).count("1")
            if is_reg:
                src = self._lanes(self._zmm[rmv] & ((1 << width) - 1),
                                  width, lane)
            else:
                raw = self._read_int(rmv, need * (lane // 8)) if need \
                    else 0
                src = self._lanes(raw, max(need, 1) * lane, lane) \
                    if need else []
            out = [0] * count
            j = 0
            for i in range(count):
                if (mask_bits >> i) & 1:
                    out[i] = src[j]
                    j += 1
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        # ---- VNNI (66 0F38 50-53, W=0)
        if op in (0x50, 0x51, 0x52, 0x53) and not w:
            kind = "busd" if op in (0x50, 0x51) else "wssd"
            result = self._vnni_dot(
                self._evex_dest_old(ctx), self._evex_src1(ctx),
                self._evex_src2(ctx), width, kind, op in (0x51, 0x53))
            self._evex_set_dest(ctx, result, 32)
            return True
        if op == 0x54:                            # vpopcntb/w (VBMI2)
            lane = 16 if w else 8
            vals = self._lanes(self._evex_src2(ctx), width, lane)
            out = [bin(v).count("1") for v in vals]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op == 0x83 and w:                      # vpmultishiftqb
            src = self._lanes(self._evex_src1(ctx), width, 64)
            idx = self._lanes(self._evex_src2(ctx), width, 8)
            out = [(src[i // 8] >> (idx[i] & 63)) & 0xFF
                   for i in range(width // 8)]
            self._evex_set_dest(ctx, self._pack_lanes(out, 8, width), 8)
            return True
        if op == 0x8F and not w:                  # vpshufbitqmb -> k
            src = self._lanes(self._evex_src1(ctx), width, 64)
            idx = self._lanes(self._evex_src2(ctx), width, 8)
            bits = 0
            for i in range(width // 8):
                if (src[i // 8] >> (idx[i] & 63)) & 1:
                    bits |= 1 << i
            self._evex_set_dest_k(ctx, bits)
            return True
        if op in (0x70, 0x71, 0x72, 0x73):
            # vpshldv/vpshrdv w/d/q: dest is one funnel half, src1 the
            # other, src2 (rm) the per-element counts (mod lane bits).
            lane = {0x70: 16, 0x72: 16}.get(op, 64 if w else 32)
            if op in (0x70, 0x72) and not w:
                return False
            dest = self._lanes(self._evex_dest_old(ctx), width, lane)
            src1 = self._lanes(self._evex_src1(ctx), width, lane)
            counts = self._lanes(self._evex_src2(ctx), width, lane)
            out = []
            for d, s, c in zip(dest, src1, counts):
                c &= lane - 1
                if op in (0x70, 0x71):            # shld: dest on top
                    out.append(((d << c) | (s >> ((lane - c) % lane)))
                               & ((1 << lane) - 1) if c else d)
                else:                             # shrd: dest below
                    out.append(((d >> c) | (s << ((lane - c) % lane)))
                               & ((1 << lane) - 1) if c else d)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0xB4, 0xB5) and w:              # vpmadd52l/huq (IFMA)
            dest = self._lanes(self._evex_dest_old(ctx), width, 64)
            src1 = self._lanes(self._evex_src1(ctx), width, 64)
            src2 = self._lanes(self._evex_src2(ctx), width, 64)
            mask52 = (1 << 52) - 1
            out = []
            for d, x, y in zip(dest, src1, src2):
                prod = (x & mask52) * (y & mask52)
                out.append(d + (prod if op == 0xB4 else prod >> 52))
            self._evex_set_dest(ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op == 0xC4:                            # vpconflictd/q (CD)
            lane = 64 if w else 32
            vals = self._lanes(self._evex_src2(ctx), width, lane)
            out = []
            for i, v in enumerate(vals):
                bits = 0
                for j in range(i):
                    if vals[j] == v:
                        bits |= 1 << j
                out.append(bits)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        a, b = self._evex_src1(ctx), self._evex_src2(ctx)
        if op == 0x00:                            # vpshufb
            lane = 64 if w else 8
            if w:
                # vpshufb is byte form; W=1 is not vpshufb
                return False
            out = []
            for base in range(0, width, 128):
                av = self._lanes((a >> base) & ((1 << 128) - 1), 128, 8)
                bv = self._lanes((b >> base) & ((1 << 128) - 1), 128, 8)
                out += [0 if idx & 0x80 else av[idx & 0x0F] for idx in bv]
            self._evex_set_dest(ctx, self._pack_lanes(out, 8, width), 8)
            return True
        if op in (0x0C, 0x0D):                    # vpermilps/pd reg
            if op == 0x0C:
                av = self._lanes(a, width, 32)
                bv = self._lanes(b, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [av[base + (bv[base + i] & 3)] for i in range(4)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 32, width), 32)
            else:
                av = self._lanes(a, width, 64)
                bv = self._lanes(b, width, 64)
                out = []
                for half in range(width // 128):
                    base = half * 2
                    out += [av[base + ((bv[base + i] >> 1) & 1)]
                            for i in range(2)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op == 0x13:                            # vcvtph2ps
            src_w = width // 2
            halves = self._lanes(self._evex_src2(ctx, src_w), src_w, 16)
            vals = [struct.unpack("<e", h.to_bytes(2, "little"))[0]
                    for h in halves]
            self._evex_set_dest(ctx, self._fp_pack(vals, width, False), 32)
            return True
        if op in (0x18, 0x19, 0x1A, 0x1B, 0x58, 0x59, 0x5A, 0x5B,
                  0x78, 0x79, 0x7A, 0x7B, 0x7C):
            if op == 0x18:                        # vbroadcastss
                v = self._evex_src2(ctx, 32)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 32), 32, width),
                    32)
            elif op == 0x19:                      # vbroadcastsd
                v = self._evex_src2(ctx, 64)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 64), 64, width),
                    64)
            elif op in (0x1A, 0x5A):              # vbroadcastf/i32x4, f64x2
                v = self._evex_src2(ctx, 128)
                out = 0
                for base in range(0, width, 128):
                    out |= v << base
                self._evex_set_dest(ctx, out, 32)
            elif op in (0x1B, 0x5B):              # vbroadcastf/i32x8, f64x4
                if is_reg or width != 512:
                    return False              # m256 source, zmm dest
                v = self._read_int(rmv, 32)
                self._evex_set_dest(ctx, v | (v << 256), 32)
            elif op in (0x7A, 0x7B, 0x7C):
                # vpbroadcastb/w/d/q from a GPR (mod=3 only; the
                # xmm/mem forms are 78/79/58/59 above)
                if not is_reg:
                    return False
                lane = {0x7A: 8, 0x7B: 16}.get(
                    op, 64 if w else 32)
                if op in (0x7A, 0x7B) and w:
                    return False
                v = self._get_reg(rmv, 8 if lane == 64 else 4,
                                  True) & ((1 << lane) - 1)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // lane),
                                          lane, width), lane)
            elif op == 0x58:                      # vpbroadcastd
                v = self._get_reg(rmv, 4, True) if is_reg \
                    else self._read_int(rmv, 4)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 32), 32, width),
                    32)
            elif op == 0x59:                      # vpbroadcastq
                v = self._get_reg(rmv, 8, True) if is_reg \
                    else self._read_int(rmv, 8)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 64), 64, width),
                    64)
            elif op == 0x78:                      # vpbroadcastb
                v = self._get_reg(rmv, 4, True) & 0xFF if is_reg \
                    else self._read_int(rmv, 1)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 8), 8, width), 8)
            else:                                 # vpbroadcastw
                v = self._get_reg(rmv, 4, True) & 0xFFFF if is_reg \
                    else self._read_int(rmv, 2)
                self._evex_set_dest(
                    ctx, self._pack_lanes([v] * (width // 16), 16, width),
                    16)
            return True
        if op in (0x1C, 0x1D, 0x1E):              # vpabsb/w/d
            lane = {0x1C: 8, 0x1D: 16, 0x1E: 32}[op]
            vals = self._lanes(b, width, lane, signed=True)
            out = [abs(v) if v != -(1 << (lane - 1)) else (1 << (lane - 1))
                   for v in vals]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if 0x20 <= op <= 0x25 or 0x30 <= op <= 0x35:
            if op >= 0x30 and ctx["prefix"] == 0x66 and op in (
                    0x30, 0x31, 0x32, 0x33, 0x34, 0x35):
                # pmovzx forms are 30-35 with 66; down-converts are F3
                pass
            signed = op < 0x30
            kind = op & 0x0F
            if kind > 5:
                return False
            src_lane, dst_lane = ((8, 16), (8, 32), (8, 64),
                                  (16, 32), (16, 64), (32, 64))[kind]
            count = width // dst_lane
            src_w = count * src_lane
            vals = self._lanes(self._evex_src2(ctx, src_w), src_w,
                               src_lane, signed=signed)
            self._evex_set_dest(
                ctx, self._pack_lanes(vals, dst_lane, width), dst_lane)
            return True
        if op in (0x26, 0x27):                    # vptestm b/w/d/q -> k
            lane = (16 if w else 8) if op == 0x26 \
                else (64 if w else 32)
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            bits = 0
            for i, (x, y) in enumerate(zip(av, bv)):
                if x & y:
                    bits |= 1 << i
            self._evex_set_dest_k(ctx, bits)
            return True
        if op == 0x28:                            # vpmuldq
            av = self._lanes(a, width, 32, signed=True)
            bv = self._lanes(b, width, 32, signed=True)
            out = [av[i] * bv[i] for i in range(0, len(av), 2)]
            self._evex_set_dest(ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op in (0x29, 0x37):                    # vpcmpeqq / vpcmpgtq -> k
            return self._evex_packed_int(ctx, op, lane_op)
        if op == 0x2A:                            # vmovntdqa load
            self._evex_set_dest(ctx, b, 64 if w else 32)
            return True
        if op == 0x2B:                            # vpackusdw
            def sat(v):
                return max(0, min(0xFFFF, v))
            out = []
            for base in range(0, width, 128):
                for val in (a, b):
                    part = (val >> base) & ((1 << 128) - 1)
                    lanes = self._lanes(part, 128, 32, signed=True)
                    out += [sat(v) for v in lanes]
            self._evex_set_dest(ctx, self._pack_lanes(out, 16, width), 16)
            return True
        if op in (0x2C, 0x2D):                    # vscalefps/pd/ss/sd
            pd = bool(w)
            scalar = op == 0x2D
            if scalar:
                av = fp_lanes(self._evex_src1(ctx, 128), pd, 128)
                bv = fp_lanes(self._evex_src2(ctx, 128), pd, 128)
            else:
                av = fp_lanes(a, pd)
                bv = fp_lanes(b, pd)
            er = ctx.get("er") or 0
            out = []
            for x, y in zip(av, bv):
                if math.isnan(x) or math.isnan(y):
                    out.append(float("nan"))
                elif math.isinf(x) or x == 0:
                    out.append(x)
                elif er:
                    from fractions import Fraction
                    if math.isinf(y):
                        out.append(math.copysign(float("inf"), x)
                                   if y > 0 else
                                   math.copysign(0.0, x))
                    else:
                        exact = Fraction(x) * \
                            Fraction(2) ** math.floor(y)
                        out.append(self._fp_round_exact(
                            exact, pd, er,
                            neg_zero=math.copysign(1.0, x) < 0))
                else:
                    exp = math.floor(y) if not math.isinf(y) else y
                    try:
                        out.append(math.ldexp(x, int(exp)))
                    except OverflowError:
                        out.append(math.copysign(float("inf"), x))
            if scalar:
                lane = 64 if pd else 32
                result = self._fp_pack(out, 128, pd)
                self._evex_scalar_dest(
                    ctx, result & ((1 << lane) - 1), pd)
            else:
                self._evex_set_dest(
                    ctx, self._fp_pack(out, width, pd),
                    64 if pd else 32)
            return True
        if op in (0x04, 0x0B):                    # vpmaddubsw/vpmulhrsw
            if w:
                return False
            if op == 0x04:
                av = self._lanes(a, width, 8)
                bv = self._lanes(b, width, 8, signed=True)
                out = []
                for i in range(0, len(av), 2):
                    v = av[i] * bv[i] + av[i + 1] * bv[i + 1]
                    out.append(max(-32768, min(32767, v)))
            else:
                av = self._lanes(a, width, 16, signed=True)
                bv = self._lanes(b, width, 16, signed=True)
                out = [((x * y + 0x4000) >> 15) & 0xFFFF
                       for x, y in zip(av, bv)]
            self._evex_set_dest(
                ctx, self._pack_lanes(out, 16, width), 16)
            return True
        if op in (0x4C, 0x4D, 0x4E, 0x4F):
            # vrcp14 (4C/4D) / vrsqrt14 (4E/4F) ps/pd/ss/sd
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op in (0x4D, 0x4F)
            src_w = 128 if scalar else width
            vals = self._lanes(self._evex_src2(ctx, src_w), src_w,
                               lane)
            out = [self._rcp14_bits(v, pd, op in (0x4E, 0x4F))
                   for v in vals]
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
            pass
        if op in (0x45, 0x46, 0x47, 0x10, 0x11, 0x12, 0x14, 0x15):
            # variable shifts: 45 srlv, 46 srav, 47 sllv (d/q by W);
            # 10 vpsrlvw, 11 vpsravw, 12 vpsllvw (word forms, W=1);
            # 14 vprorvd/q, 15 vprolvd/q (d/q by W)
            if op in (0x14, 0x15):                # vprorv/vprolv d/q
                lane = 64 if w else 32
                av = self._lanes(a, width, lane)
                bv = self._lanes(b, width, lane)
                out = []
                for v, count in zip(av, bv):
                    c = count & (lane - 1)
                    if op == 0x15:
                        out.append(((v << c)
                                    | (v >> ((lane - c) % lane)))
                                   & ((1 << lane) - 1) if c else v)
                    else:
                        out.append(((v >> c)
                                    | (v << ((lane - c) % lane)))
                                   & ((1 << lane) - 1) if c else v)
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
                return True
            if op in (0x10, 0x11, 0x12) and not w:
                return False
            lane = 16 if op in (0x10, 0x11, 0x12) \
                else (64 if w else 32)
            av = self._lanes(a, width, lane, signed=(op in (0x46, 0x11)))
            bv = self._lanes(b, width, lane)
            out = []
            for v, count in zip(av, bv):
                if op in (0x45, 0x10):
                    out.append(0 if count >= lane else
                               (v & ((1 << lane) - 1)) >> count)
                elif op in (0x46, 0x11):
                    out.append(v >> min(count, lane - 1))
                else:
                    out.append(0 if count >= lane else v << count)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x16, 0x36):                    # vpermps / vpermd
            av = self._lanes(a, width, 32)
            bv = self._lanes(b, width, 32)
            n = width // 32
            out = [bv[idx & (n - 1)] for idx in av]
            self._evex_set_dest(ctx, self._pack_lanes(out, 32, width), 32)
            return True
        minmax = {0x38: (8, min, True), 0x39: (32, min, True),
                  0x3A: (16, min, False), 0x3B: (32, min, False),
                  0x3C: (8, max, True), 0x3D: (32, max, True),
                  0x3E: (16, max, False), 0x3F: (32, max, False)}
        if op in minmax:
            lane, fn, signed = minmax[op]
            self._evex_set_dest(ctx, lane_op(lane, fn, signed), lane)
            return True
        if op == 0x40:                            # vpmulld / vpmullq
            lane = 64 if w else 32
            self._evex_set_dest(
                ctx, lane_op(lane, lambda x, y: (x * y) & ((1 << lane) - 1),
                             True), lane)
            return True
        if op in (0x42, 0x43):                    # vgetexpps/pd/ss/sd
            pd = bool(w)
            scalar = op == 0x43
            vals = fp_lanes(self._evex_src2(ctx, 128), pd, 128) \
                if scalar else fp_lanes(b, pd)
            out = []
            for y in vals:
                if math.isnan(y):
                    out.append(float("nan"))
                elif math.isinf(y):
                    out.append(float("inf"))
                elif y == 0:
                    out.append(float("-inf"))
                else:
                    _m, e = math.frexp(abs(y))
                    out.append(float(e - 1))
            if scalar:
                lane = 64 if pd else 32
                result = self._fp_pack(out, 128, pd)
                self._evex_scalar_dest(
                    ctx, result & ((1 << lane) - 1), pd)
            else:
                self._evex_set_dest(
                    ctx, self._fp_pack(out, width, pd),
                    64 if pd else 32)
            return True
        if op == 0x44:                            # vplzcntd/q
            lane = 64 if w else 32
            vals = self._lanes(b, width, lane)
            out = [lane - v.bit_length() if v else lane for v in vals]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op == 0x55:                            # vpopcntd/q
            lane = 64 if w else 32
            vals = self._lanes(b, width, lane)
            out = [bin(v).count("1") for v in vals]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x64, 0x65, 0x66):              # vblendmps/pd, vpblendmd/q
            # writemask selects src2 lanes; aaa is the blend mask, so
            # the generic writemask path must not also apply.
            lane = 64 if w else 32
            mask_bits = self.k[ctx["mask"]] if ctx["mask"] else 0
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            out = [bv[i] if (mask_bits >> i) & 1 else av[i]
                   for i in range(width // lane)]
            saved_mask = ctx["mask"]
            ctx["mask"] = 0
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            ctx["mask"] = saved_mask
            return True
        if op in (0x75, 0x76, 0x77, 0x7D, 0x7E, 0x7F, 0x8D):
            # two-source permutes: 75/7D b/w, 76/7E d/q, 77/7F ps/pd,
            # 8D vpermb/w (index in src1, table in src2)
            lane = {0x75: 8 if not w else 16, 0x7D: 8 if not w else 16,
                    0x8D: 8 if not w else 16,
                    0x76: 64 if w else 32, 0x7E: 64 if w else 32,
                    0x77: 64 if w else 32, 0x7F: 64 if w else 32}[op]
            n = width // lane
            if op == 0x8D:
                idx = self._lanes(a, width, lane)
                table = self._lanes(b, width, lane)
                out = [table[i & (n - 1)] for i in idx]
            elif op in (0x7D, 0x7E, 0x7F):
                # vpermt2: index in dest, tables src1 (low) + src2 (high)
                idx = self._lanes(self._evex_dest_old(ctx), width, lane)
                table = self._lanes(a, width, lane) + \
                    self._lanes(b, width, lane)
                out = [table[i & (2 * n - 1)] for i in idx]
            else:
                # vpermi2: index in src1, tables dest (low) + src2 (high)
                idx = self._lanes(a, width, lane)
                table = self._lanes(self._evex_dest_old(ctx), width, lane) \
                    + self._lanes(b, width, lane)
                out = [table[i & (2 * n - 1)] for i in idx]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        return False

    def _evex_pmov(self, ctx, op):
        """F3-prefix 0F38 pmov mask/down-convert forms."""
        width, w = ctx["width"], ctx["w"]
        is_reg, rmv = ctx["rm"]
        if op in (0x28, 0x38):                    # vpmovm2b/w/d/q
            lane = {(0x28, 0): 8, (0x28, 1): 16,
                    (0x38, 0): 32, (0x38, 1): 64}[(op, w)]
            if not is_reg:
                return False
            kbits = self.k[rmv & 7]
            out = [((1 << lane) - 1) if (kbits >> i) & 1 else 0
                   for i in range(width // lane)]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x29, 0x39):                    # vpmovb/w/d/q2m
            lane = {(0x29, 0): 8, (0x29, 1): 16,
                    (0x39, 0): 32, (0x39, 1): 64}[(op, w)]
            src = self._evex_src2(ctx)
            vals = self._lanes(src, width, lane)
            bits = 0
            for i, v in enumerate(vals):
                if (v >> (lane - 1)) & 1:
                    bits |= 1 << i
            self._evex_set_dest_k(ctx, bits)
            return True
        # down-converts: op&0x0F selects wb/db/qb/dw/qw/qd, the high
        # nibble the flavour (1 unsigned-saturating, 2 signed-
        # saturating, 3 truncating).  The ModRM reg field is the
        # source vector; rm is the destination (register or memory).
        src_lane, dst_lane = ((16, 8), (32, 8), (64, 8),
                              (32, 16), (64, 16), (64, 32))[op & 0x0F]
        count = width // src_lane
        out_w = count * dst_lane
        vals = self._lanes(self._zmm[ctx["ridx"]]
                           & ((1 << width) - 1), width, src_lane,
                           signed=True)
        if op >> 4 == 1:                          # unsigned saturate
            vals = [max(0, min((1 << dst_lane) - 1, v)) for v in vals]
        elif op >> 4 == 2:                        # signed saturate
            vals = [max(-(1 << (dst_lane - 1)),
                        min((1 << (dst_lane - 1)) - 1, v)) for v in vals]
        result = self._pack_lanes(vals, dst_lane, out_w)
        if is_reg:
            if ctx["mask"]:
                old = self._zmm[rmv] & ((1 << out_w) - 1)
                merged = 0
                for i in range(count):
                    lm = ((1 << dst_lane) - 1) << (i * dst_lane)
                    if (self.k[ctx["mask"]] >> i) & 1:
                        merged |= result & lm
                    elif not ctx["zeroing"]:
                        merged |= old & lm
                result = merged
            self._zmm[rmv] = result & ((1 << out_w) - 1)
        else:
            if ctx["mask"]:
                for i in range(count):
                    if (self.k[ctx["mask"]] >> i) & 1:
                        self._write_int(
                            rmv + i * (dst_lane // 8),
                            (result >> (i * dst_lane))
                            & ((1 << dst_lane) - 1), dst_lane // 8)
            else:
                self._write_int(rmv, result, out_w // 8)
        return True

    def _evex_3a(self, ctx, op, fp_lanes, lane_op):
        prefix, width, w = ctx["prefix"], ctx["width"], ctx["w"]
        is_reg, rmv = ctx["rm"]
        if op in (0x52, 0x53) and prefix == 0x66:
            # AVX10.2 vminmaxps/pd (52) and vminmaxss/sd (53),
            # imm8 control; executed but AVX10 stays
            # unadvertised (see module docstring).
            imm = self._fetch1()
            if imm & 0xE0:
                return False              # imm8[7:5] reserved
            pd = bool(w)
            lane = 64 if pd else 32
            _e, _f, _bias, sign_bit, inf_bits, quiet = \
                self._fp_format(pd)
            scalar = op == 0x53
            src_w = 128 if scalar else width
            av = self._lanes(self._evex_src1(ctx, src_w), src_w,
                             lane)
            if scalar and not is_reg:
                bv = [self._read_int(rmv, lane // 8)]
            else:
                bv = self._lanes(self._evex_src2(ctx, src_w),
                                 src_w, lane)
            out = [self._minmax_bits(x, y, sign_bit, inf_bits,
                                     quiet, imm)
                   for x, y in zip(av, bv)]
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
        a, b = self._evex_src1(ctx), self._evex_src2(ctx)
        if op in (0xCE, 0xCF) and prefix == 0x66 and w:
            imm = self._fetch1()              # vgf2p8affine(invb)qb
            result = self._gfni_exec(
                "affine" if op == 0xCE else "affineinv", a, b, width, imm)
            self._evex_set_dest(ctx, result, 8)
            return True
        if op in (0x70, 0x71, 0x72, 0x73) and prefix == 0x66:
            # vpshld/vpshrd w/d/q imm8 (VBMI2 funnel shifts; count is
            # taken modulo the lane width)
            imm = self._fetch1()
            lane = {0x70: 16, 0x72: 16}.get(op, 64 if w else 32)
            if op in (0x70, 0x72) and not w:
                return False
            count = imm & (lane - 1)
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            out = []
            for x, y in zip(av, bv):
                if op in (0x70, 0x71):            # shld: src1 on top
                    out.append(((x << count)
                                | (y >> ((lane - count) % lane)))
                               & ((1 << lane) - 1) if count else x)
                else:                             # shrd: src1 below
                    out.append(((x >> count)
                                | (y << ((lane - count) % lane)))
                               & ((1 << lane) - 1) if count else x)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x00, 0x01) and prefix == 0x66:  # vpermq/vpermpd imm
            imm = self._fetch1()
            lanes = self._lanes(b, width, 64)
            out = []
            for half in range(width // 256):
                base = half * 4
                out += [lanes[base + ((imm >> (i * 2)) & 3)]
                        for i in range(4)]
            self._evex_set_dest(ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op == 0x03 and prefix == 0x66:         # valignd/q imm
            imm = self._fetch1()
            lane = 64 if w else 32
            av = self._lanes(a, width, lane)
            bv = self._lanes(b, width, lane)
            concat = bv + av
            n = width // lane
            out = [concat[imm + i] if imm + i < 2 * n else 0
                   for i in range(n)]
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op in (0x04, 0x05) and prefix == 0x66:  # vpermilps/pd imm
            imm = self._fetch1()
            if op == 0x04:
                av = self._lanes(b, width, 32)
                out = []
                for half in range(width // 128):
                    base = half * 4
                    out += [av[base + ((imm >> (i * 2)) & 3)]
                            for i in range(4)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 32, width), 32)
            else:
                av = self._lanes(b, width, 64)
                out = []
                for half in range(width // 128):
                    base = half * 2
                    out += [av[base + ((imm >> (i * 2)) & 1)]
                            for i in range(2)]
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, 64, width), 64)
            return True
        if op in (0x06, 0x23, 0x43) and prefix == 0x66:
            # vperm2f128-class / vshuff32x4 (23) / vshufi32x4 (43) imm
            imm = self._fetch1()
            if width < 256:
                return False
            out = 0
            chunks_a = [(a >> (i * 128)) & ((1 << 128) - 1)
                        for i in range(width // 128)]
            chunks_b = [(b >> (i * 128)) & ((1 << 128) - 1)
                        for i in range(width // 128)]
            if width == 256:
                halves = chunks_a + chunks_b
                lo = 0 if imm & 0x08 else halves[imm & 3]
                hi = 0 if imm & 0x80 else halves[(imm >> 4) & 3]
                out = lo | (hi << 128)
            else:
                # 512: imm selects 128-bit chunks for low/high 256 halves
                sel = [imm & 3, (imm >> 2) & 3, (imm >> 4) & 3,
                       (imm >> 6) & 3]
                chunks = []
                for i, s in enumerate(sel):
                    chunks.append(chunks_a[s] if i < 2 else chunks_b[s])
                for i, c in enumerate(chunks):
                    out |= c << (i * 128)
            self._evex_set_dest(ctx, out, 32)
            return True
        if op in (0x08, 0x09, 0x0A, 0x0B) and prefix == 0x66:
            imm = self._fetch1()                  # vrndscaleps/pd/ss/sd
            pd = op in (0x09, 0x0B)
            scalar = op in (0x0A, 0x0B)
            mode = imm & 3
            if imm & 4:
                mode = 0
            frac_bits = (imm >> 4) & 0xF

            def rnd(x):
                if math.isnan(x) or math.isinf(x):
                    return x
                scale = 2.0 ** frac_bits
                y = x * scale
                if mode == 0:
                    r = float(round(y))
                elif mode == 1:
                    r = float(math.floor(y))
                elif mode == 2:
                    r = float(math.ceil(y))
                else:
                    r = float(math.trunc(y))
                r = r / scale
                return math.copysign(r, x) if r == 0 else r
            vals = fp_lanes(b, pd)
            result = self._fp_pack([rnd(v) for v in vals], width, pd)
            if scalar:
                lane = 64 if pd else 32
                self._evex_scalar_dest(ctx, result & ((1 << lane) - 1), pd)
            else:
                self._evex_set_dest(ctx, result, 64 if pd else 32)
            return True
        if op == 0x0F and prefix == 0x66:         # vpalignr imm
            imm = self._fetch1()
            out = 0
            for base in range(0, width, 128):
                hi = (a >> base) & ((1 << 128) - 1)
                lo = (b >> base) & ((1 << 128) - 1)
                concat = (hi << 128) | lo
                piece = 0 if imm * 8 >= 256 else \
                    (concat >> (imm * 8)) & ((1 << 128) - 1)
                out |= piece << base
            self._evex_set_dest(ctx, out, 8)
            return True
        if op in (0x18, 0x38, 0x1A, 0x3A) and prefix == 0x66:
            # vinsertf32x4/i32x4/f64x2 (18/38, xmm source) and
            # vinsertf32x8/i32x8/f64x4/i64x4 (1A/3A, ymm source,
            # zmm dest, imm8[0] selects the half)
            imm = self._fetch1()
            if op in (0x1A, 0x3A):
                if width != 512:
                    return False
                src256 = self._evex_src2(ctx, 256)
                pos = imm & 1
                result = (a & ~(((1 << 256) - 1) << (pos * 256))) \
                    | (src256 << (pos * 256))
                self._evex_set_dest(ctx, result, 32)
                return True
            src128 = self._evex_src2(ctx, 128)
            base = a
            pos = (imm & 3) % (width // 128)
            result = (base & ~(((1 << 128) - 1) << (pos * 128))) \
                | (src128 << (pos * 128))
            self._evex_set_dest(ctx, result, 32)
            return True
        if op in (0x19, 0x39, 0x1B, 0x3B) and prefix == 0x66:
            # vextractf32x4/i32x4/f64x2 (19/39) and
            # vextractf32x8/i32x8/f64x4/i64x4 (1B/3B, ymm dest)
            imm = self._fetch1()
            src = self._zmm[ctx["ridx"]]
            if op in (0x1B, 0x3B):
                if width != 512:
                    return False
                chunk_w, pos = 256, imm & 1
            else:
                chunk_w, pos = 128, (imm & 3) % (width // 128)
            half = (src >> (pos * chunk_w)) & ((1 << chunk_w) - 1)
            lane = 64 if w else 32
            if is_reg:
                if ctx["mask"]:
                    old = self._zmm[rmv] & ((1 << chunk_w) - 1)
                    out = 0
                    for i in range(chunk_w // lane):
                        lm = ((1 << lane) - 1) << (i * lane)
                        if (self.k[ctx["mask"]] >> i) & 1:
                            out |= half & lm
                        elif not ctx["zeroing"]:
                            out |= old & lm
                    half = out
                self._zmm[rmv] = half
            elif ctx["mask"]:
                for i in range(chunk_w // lane):
                    if (self.k[ctx["mask"]] >> i) & 1:
                        self._write_int(
                            rmv + i * (lane // 8),
                            (half >> (i * lane)) & ((1 << lane) - 1),
                            lane // 8)
            else:
                self._write_int(rmv, half, chunk_w // 8)
            return True
        if op == 0x1D and prefix == 0x66:         # vcvtps2ph imm
            # ModRM reg is the source, rm the destination (like the
            # pmov down-converts); imm rounding modes other than the
            # MXCSR default are approximated by round-to-nearest-even.
            imm = self._fetch1()
            src = self._zmm[ctx["ridx"]] & ((1 << width) - 1)
            vals = fp_lanes(src, False)
            packed = b"".join(struct.pack("<e", v) for v in vals)
            val = int.from_bytes(packed, "little")
            out_w = width // 2
            if is_reg:
                if ctx["mask"]:
                    old = self._zmm[rmv] & ((1 << out_w) - 1)
                    merged = 0
                    for i in range(out_w // 16):
                        lm = 0xFFFF << (i * 16)
                        if (self.k[ctx["mask"]] >> i) & 1:
                            merged |= val & lm
                        elif not ctx["zeroing"]:
                            merged |= old & lm
                    val = merged
                self._zmm[rmv] = val & ((1 << out_w) - 1)
            elif ctx["mask"]:
                for i in range(out_w // 16):
                    if (self.k[ctx["mask"]] >> i) & 1:
                        self._write_int(rmv + i * 2,
                                        (val >> (i * 16)) & 0xFFFF, 2)
            else:
                self._write_int(rmv, val, out_w // 8)
            return True
        if op in (0x1E, 0x1F, 0x3E, 0x3F) and prefix == 0x66:
            imm = self._fetch1() & 7              # vpcmp* imm -> k
            lane = {0x1E: 64 if w else 32, 0x1F: 64 if w else 32,
                    0x3E: 16 if w else 8, 0x3F: 16 if w else 8}[op]
            unsigned = op in (0x1E, 0x3E)
            av = self._lanes(a, width, lane, signed=not unsigned)
            bv = self._lanes(b, width, lane, signed=not unsigned)
            bits = 0
            for i, (x, y) in enumerate(zip(av, bv)):
                r = (x == y, x < y, x <= y, False,
                     x != y, x >= y, x > y, True)[imm]
                if r:
                    bits |= 1 << i
            self._evex_set_dest_k(ctx, bits)
            return True
        if op == 0x25 and prefix == 0x66:         # vpternlogd/q imm
            imm = self._fetch1()
            lane = 64 if w else 32
            av = self._lanes(self._evex_dest_old(ctx), width, lane)
            bv = self._lanes(a, width, lane)
            cv = self._lanes(b, width, lane)
            out = []
            for x, y, z in zip(av, bv, cv):
                r = 0
                for bit in range(lane):
                    idx = (((x >> bit) & 1) << 2) | (((y >> bit) & 1) << 1) \
                        | ((z >> bit) & 1)
                    if (imm >> idx) & 1:
                        r |= 1 << bit
                out.append(r)
            self._evex_set_dest(ctx, self._pack_lanes(out, lane, width),
                                lane)
            return True
        if op == 0x44 and prefix == 0x66:         # vpclmulqdq imm
            imm = self._fetch1()
            out = 0
            for base in range(0, width, 128):
                av = (a >> base) & ((1 << 128) - 1)
                bv = (b >> base) & ((1 << 128) - 1)
                x = (av >> 64) & MASK64 if imm & 0x01 else av & MASK64
                y = (bv >> 64) & MASK64 if imm & 0x10 else bv & MASK64
                out |= self._clmul64(x, y) << base
            self._evex_set_dest(ctx, out, 64)
            return True
        if op in (0x14, 0x15, 0x16, 0x17) and prefix == 0x66:
            imm = self._fetch1()                  # vpextrb/w/d/q, extractps
            src = self._zmm[ctx["ridx"]]
            if op == 0x14:
                val, size = (src >> ((imm & 15) * 8)) & 0xFF, 1
            elif op == 0x15:
                val, size = (src >> ((imm & 7) * 16)) & 0xFFFF, 2
            elif op == 0x17:
                val, size = (src >> ((imm & 3) * 32)) & 0xFFFFFFFF, 4
            else:
                size = 8 if w else 4
                val = (src >> ((imm & (1 if size == 8 else 3)) * size * 8)) \
                    & ((1 << (size * 8)) - 1)
            if is_reg:
                self._set_reg(rmv, val, 8 if (op == 0x16 and w) else 4,
                              True)
            else:
                self._write_int(rmv, val, size)
            return True
        if op in (0x20, 0x22) and prefix == 0x66:  # vpinsrb/d/q imm
            imm = self._fetch1()
            size = 1 if op == 0x20 else (8 if w else 4)
            src = self._get_reg(rmv, 4 if size < 8 else 8, True) \
                if is_reg else self._read_int(rmv, size)
            count = 16 // size
            shift = (imm % count) * size * 8
            base = self._evex_src1(ctx, 128)
            merged = (base & ~(((1 << (size * 8)) - 1) << shift)) \
                | ((src & ((1 << (size * 8)) - 1)) << shift)
            self._zmm[ctx["ridx"]] = merged & ((1 << 128) - 1)
            return True
        if op == 0x21 and prefix == 0x66:         # vinsertps imm
            imm = self._fetch1()
            src = self._zmm[rmv] if is_reg else self._read_int(rmv, 4)
            dword = (src >> (((imm >> 6) & 3) * 32)) & 0xFFFFFFFF \
                if is_reg else src
            base = self._evex_src1(ctx, 128)
            pos = (imm >> 4) & 3
            result = (base & ~(0xFFFFFFFF << (pos * 32))) \
                | (dword << (pos * 32))
            for i in range(4):
                if (imm >> i) & 1:
                    result &= ~(0xFFFFFFFF << (i * 32))
            self._zmm[ctx["ridx"]] = result & ((1 << 128) - 1)
            return True
        if op in (0x26, 0x27) and prefix == 0x66:
            imm = self._fetch1()                  # vgetmantps/pd/ss/sd
            if imm & 0xF0:
                return False                      # imm8[7:4] must be 0
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op == 0x27
            src_w = 128 if scalar else width
            vals = self._lanes(self._evex_src2(ctx, src_w), src_w,
                               lane)
            out = [self._getmant_bits(v, pd, imm) for v in vals]
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
        if op in (0x50, 0x51) and prefix == 0x66:
            imm = self._fetch1()                  # vrangeps/pd/ss/sd
            if imm & 0xF0:
                return False
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op == 0x51
            src_w = 128 if scalar else width
            av = self._lanes(self._evex_src1(ctx, src_w), src_w, lane)
            bv = self._lanes(self._evex_src2(ctx, src_w), src_w, lane)
            out = [self._range_bits(x, y, pd, imm)
                   for x, y in zip(av, bv)]
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
        if op in (0x56, 0x57) and prefix == 0x66:
            imm = self._fetch1()                  # vreduceps/pd/ss/sd
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op == 0x57
            src_w = 128 if scalar else width
            vals = self._lanes(self._evex_src2(ctx, src_w), src_w,
                               lane)
            out = [self._reduce_bits(v, pd, imm) for v in vals]
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
        if op in (0x54, 0x55) and prefix == 0x66:
            # vfixupimmps/pd/ss/sd: src1 lanes are classified,
            # the matching src2 dword is the 8-entry action
            # table (4 bits per class), action 0 preserves the
            # dest lane.  imm8 requests MXCSR exception flags
            # per class (ZE bit2 / IE bit0 of MXCSR).
            imm = self._fetch1()
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op == 0x55
            src_w = 128 if scalar else width
            vals = self._lanes(self._evex_src1(ctx, src_w), src_w,
                               lane)
            tables = self._lanes(self._evex_src2(ctx, src_w), src_w,
                                 32)
            dest_old = self._lanes(
                self._evex_dest_old(ctx, src_w), src_w, lane)
            out = []
            for i, v in enumerate(vals):
                cls = self._fixup_class(v, pd)
                table = tables[i * (lane // 32)]
                action = (table >> (cls * 4)) & 0xF
                out.append(self._fixup_action(
                    action, v, dest_old[i], pd))
                if not ctx["mask"] or \
                        (self.k[ctx["mask"]] >> i) & 1:
                    # imm8: zero -> ZE(0)/IE(1), +1 -> ZE(2)/IE(3),
                    # SNaN(4)/-inf(5)/neg(6)/+inf(7) -> IE
                    if cls == 2:
                        if imm & 1:
                            self.mxcsr |= 1 << 2
                        if imm & 2:
                            self.mxcsr |= 1
                    elif cls == 3:
                        if imm & 4:
                            self.mxcsr |= 1 << 2
                        if imm & 8:
                            self.mxcsr |= 1
                    elif cls in (1, 4, 5, 6) and imm & (
                            1 << {1: 4, 4: 5, 6: 6, 5: 7}[cls]):
                        self.mxcsr |= 1
            if scalar:
                self._evex_scalar_dest(ctx, out[0], pd)
            else:
                self._evex_set_dest(
                    ctx, self._pack_lanes(out, lane, width), lane)
            return True
        if op in (0x66, 0x67) and prefix == 0x66:
            imm = self._fetch1()                  # vfpclassps/pd/ss/sd
            pd = bool(w)
            lane = 64 if pd else 32
            scalar = op == 0x67
            src_w = 128 if scalar else width
            vals = self._lanes(self._evex_src2(ctx, src_w), src_w,
                               lane)
            bits = 0
            for i, v in enumerate(vals):
                if imm & self._fp_class_mask(v, pd):
                    bits |= 1 << i
            if scalar:
                bits &= 1
            self._evex_set_dest_k(ctx, bits)
            return True
        return False


    def _exec_vex(self, first, start, seg_base, addr32):
        if first == 0xC5:
            b = self._fetch1()
            r_bit = 0 if b & 0x80 else 1
            x_bit = b_bit = 0
            vvvv = (~(b >> 3)) & 0xF
            vex_l = (b >> 2) & 1
            pp = b & 3
            map_ = 0x0F
            w_bit = 0
        else:
            b = self._fetch1()
            r_bit = 0 if b & 0x80 else 1
            x_bit = 0 if b & 0x40 else 1
            b_bit = 0 if b & 0x20 else 1
            m = b & 0x1F
            map_ = {1: 0x0F, 2: 0x38, 3: 0x3A}.get(m)
            if map_ is None:
                raise UnsupportedOpcode(first, start, f"VEX map {m}")
            b = self._fetch1()
            w_bit = (b >> 7) & 1
            vvvv = (~(b >> 3)) & 0xF
            vex_l = (b >> 2) & 1
            pp = b & 3
        prefix = (0, 0x66, 0xF3, 0xF2)[pp]
        op = self._fetch1()
        vex = {"L": vex_l, "vvvv": vvvv, "W": w_bit}
        bits3 = (r_bit, x_bit, b_bit)
        if map_ == 0x38 and op in (0x49, 0x4B, 0x5C, 0x5E):
            if self._exec_amx(prefix, op, bits3, w_bit, vex_l,
                              vvvv, seg_base, addr32, start):
                return
            raise UnsupportedOpcode(
                op, start, f"VEX AMX-adjacent map 38 op {op:02x} "
                f"pp {pp} (unadvertised AMX extension)")
        if map_ == 0x38 and op in (0x90, 0x91, 0x92, 0x93) \
                and prefix == 0x66:
            if self._exec_gather_vex(op, bits3, w_bit, vex_l, vvvv,
                                     seg_base, addr32, start):
                return
        if self._exec_kop(prefix, map_, op, bits3, w_bit, vex_l, vvvv,
                          seg_base, addr32, start):
            return
        if map_ == 0x38 and not w_bit and op in (0x50, 0x51, 0x52,
                                                0x53, 0x72):
            if self._exec_vex_vnni_bf16(prefix, op, bits3, vex_l, vvvv,
                                        seg_base, addr32):
                return
        if not self._exec_sse(prefix, map_, op, bits3,
                              w_bit, True, seg_base, addr32, start, vex):
            raise UnsupportedOpcode(
                op, start,
                f"VEX {'256' if vex_l else '128'} map {map_:02x} "
                f"op {op:02x} pp {pp}")

    def _exec_vex_vnni_bf16(self, prefix, op, bits3, vex_l, vvvv,
                            seg_base, addr32):
        """AVX-VNNI / AVX-VNNI-INT8 / AVX512-BF16 VEX forms (0F38
        50-53 dot products, 72 bf16 converts).  Returns False for
        prefix/op combinations that are not these instructions."""
        width = 256 if vex_l else 128
        if op in (0x50, 0x51):
            kind = {0x66: "busd", 0: "buud", 0xF3: "bsud",
                    0xF2: "bssd"}.get(prefix)
            if kind is None:
                return False
        elif op in (0x52, 0x53):
            if prefix == 0x66:
                kind = "wssd"
            elif prefix == 0xF3 and op == 0x52:
                kind = "bf16"
            else:
                return False
        elif prefix not in (0xF3, 0xF2):          # op 0x72 converts
            return False
        ridx, is_reg, rmv = self._decode_modrm(
            bits3[0], bits3[1], bits3[2], seg_base, addr32)
        src2 = self._ymm[rmv] & ((1 << width) - 1) if is_reg \
            else self._read_int(rmv, width // 8)
        src1 = self._ymm[vvvv] & ((1 << width) - 1)
        if op == 0x72 and prefix == 0xF3:         # vcvtneps2bf16
            out = [self._f32_to_bf16(v)
                   for v in self._lanes(src2, width, 32)]
            self._ymm[ridx] = self._pack_lanes(out, 16, width // 2)
            return True
        if op == 0x72:                            # vcvtne2ps2bf16
            lo = [self._f32_to_bf16(v)
                  for v in self._lanes(src2, width, 32)]
            hi = [self._f32_to_bf16(v)
                  for v in self._lanes(src1, width, 32)]
            self._ymm[ridx] = self._pack_lanes(lo + hi, 16, width)
            return True
        acc = self._ymm[ridx] & ((1 << width) - 1)
        if kind == "bf16":
            result = self._bf16_dot(acc, src1, src2, width)
        else:
            result = self._vnni_dot(acc, src1, src2, width, kind,
                                    op in (0x51, 0x53))
        self._ymm[ridx] = result & ((1 << width) - 1)
        return True

    # ---- AMX tile instructions -------------------------------------------
    def _tile_cfg_bytes(self):
        """TILECFG in the 64-byte LDTILECFG/STTILECFG/XSAVE format:
        palette, start_row, reserved, colsb[8] u16 @16, reserved,
        rows[8] @48, reserved.  Palette 0 stores all zeros."""
        if self.tile_palette == 0:
            return bytes(64)
        buf = bytearray(64)
        buf[0] = self.tile_palette
        buf[1] = self.tile_start_row & 0xFF
        for i in range(8):
            struct.pack_into("<H", buf, 16 + 2 * i, self.tile_colsb[i])
            buf[48 + i] = self.tile_rows[i]
        return bytes(buf)

    @staticmethod
    def _tile_cfg_parse(buf, start):
        """Validate a 64-byte tile config; returns (palette,
        start_row, rows, colsb).  Palette 0 ignores every other
        byte (INIT state).  Palette 1: reserved bytes zero, each
        tile rows<=16 and colsb<=64, rows/colsb both zero or both
        nonzero.  Anything else is #GP, as on hardware."""
        palette = buf[0]
        if palette == 0:
            return (0, 0, [0] * 8, [0] * 8)
        if palette != 1 or any(buf[2:16]) or any(buf[32:48]) \
                or any(buf[56:64]):
            raise Trap("gp", start)
        rows = [buf[48 + i] for i in range(8)]
        colsb = [struct.unpack_from("<H", buf, 16 + 2 * i)[0]
                 for i in range(8)]
        for r, c in zip(rows, colsb):
            if r > 16 or c > 64 or (r == 0) != (c == 0):
                raise Trap("gp", start)
        return (1, buf[1], rows, colsb)

    def _tile_release(self):
        self.tile_palette = 0
        self.tile_start_row = 0
        self.tile_rows = [0] * 8
        self.tile_colsb = [0] * 8
        for t in self.tmm:
            t[:] = bytes(1024)

    def _tile_check_data(self, start):
        """IA32_XFD[18] blocks tile-data instructions with #NM
        (and records the bit in IA32_XFD_ERR).  LDTILECFG,
        STTILECFG and TILERELEASE never come through here."""
        if self.xfd & (1 << 18):
            self.xfd_err |= 1 << 18
            raise Trap("nm", start)

    def _tile_valid(self, t, start, colsb_dword=False):
        if self.tile_palette != 1 or self.tile_rows[t] == 0:
            raise Trap("ud", start)
        if colsb_dword and self.tile_colsb[t] % 4:
            raise Trap("ud", start)

    @staticmethod
    def _amx_f32_ftz(bits):
        if (bits & 0x7F800000) == 0 and (bits & 0x7FFFFF):
            return bits & 0x80000000
        return bits

    @staticmethod
    def _amx_f32_val(bits):
        """FP32 bits -> Python float with DAZ (denormal -> signed
        zero), the TDPBF16PS input rule."""
        if (bits & 0x7F800000) == 0 and (bits & 0x7FFFFF):
            bits &= 0x80000000
        return struct.unpack("<f", struct.pack("<I", bits))[0]

    @staticmethod
    def _amx_f32_add(x_bits, y_bits):
        """One TDPBF16PS FP32 add: RNE, DAZ in, FTZ out, NaN
        quieted and propagated (x first), MXCSR untouched."""
        from fractions import Fraction
        for bits in (x_bits, y_bits):
            if (bits & 0x7F800000) == 0x7F800000 and bits & 0x7FFFFF:
                return bits | 0x400000
        x = X86Min._amx_f32_val(x_bits)
        y = X86Min._amx_f32_val(y_bits)
        if math.isinf(x) or math.isinf(y):
            if math.isinf(x) and math.isinf(y) and (x > 0) != (y > 0):
                return 0xFFC00000
            return x_bits if math.isinf(x) else y_bits
        exact = Fraction(x) + Fraction(y)
        neg_zero = x == 0 and y == 0 and \
            math.copysign(1.0, x) < 0 and math.copysign(1.0, y) < 0
        bits = X86Min._round_fraction_to_bits(
            exact, 8, 23, neg_zero=neg_zero)
        return X86Min._amx_f32_ftz(bits)

    @staticmethod
    def _amx_bf16_fma(acc_bits, a16, b16):
        """One TDPBF16PS FMA step acc += bf16(a)*bf16(b): single
        RNE rounding of the exact sum, DAZ in, FTZ out."""
        from fractions import Fraction
        a_bits, b_bits = a16 << 16, b16 << 16
        for bits in (a_bits, b_bits, acc_bits):
            if (bits & 0x7F800000) == 0x7F800000 and bits & 0x7FFFFF:
                return bits | 0x400000
        acc = X86Min._amx_f32_val(acc_bits)
        fa = X86Min._amx_f32_val(a_bits)
        fb = X86Min._amx_f32_val(b_bits)
        if math.isinf(fa) or math.isinf(fb):
            if fa == 0 or fb == 0:
                return 0xFFC00000
            prod_neg = (math.copysign(1.0, fa) < 0) != \
                (math.copysign(1.0, fb) < 0)
            if math.isinf(acc) and (acc > 0) == prod_neg:
                return 0xFFC00000
            return 0xFF800000 if prod_neg else 0x7F800000
        if math.isinf(acc):
            return acc_bits
        exact = Fraction(acc) + Fraction(fa) * Fraction(fb)
        prod_neg = (math.copysign(1.0, fa) < 0) != \
            (math.copysign(1.0, fb) < 0)
        neg_zero = acc == 0 and (fa == 0 or fb == 0) and \
            math.copysign(1.0, acc) < 0 and prod_neg
        bits = X86Min._round_fraction_to_bits(
            exact, 8, 23, neg_zero=neg_zero)
        return X86Min._amx_f32_ftz(bits)

    def _exec_amx(self, prefix, op, bits3, w_bit, vex_l, vvvv,
                  seg_base, addr32, start):
        """AMX-TILE/INT8/BF16 (VEX.128 0F38 49/4B/5C/5E).
        Returns False for encodings that are not these
        instructions (e.g. TDPFP16PS, F2 5C), which stay
        UnsupportedOpcode and unadvertised."""
        r_bit, x_bit, b_bit = bits3
        if op == 0x49:
            kind = {0: "cfg", 0x66: "stcfg", 0xF2: "zero"}.get(prefix)
        elif op == 0x4B:
            kind = {0xF2: "load", 0x66: "loadt1",
                    0xF3: "store"}.get(prefix)
        elif op == 0x5C:
            kind = "bf16" if prefix == 0xF3 else None
        else:                             # 0x5E, all four pp forms
            kind = {0: "buud", 0x66: "busd", 0xF3: "bsud",
                    0xF2: "bssd"}[prefix]
        if kind is None:
            return False
        if vex_l or w_bit or r_bit:
            raise Trap("ud", start)
        if kind in ("bf16", "buud", "busd", "bsud", "bssd"):
            return self._exec_amx_tdp(kind, bits3, vvvv, start)
        if vvvv != 0:                     # VEX.vvvv must be 1111b
            raise Trap("ud", start)
        if kind in ("load", "loadt1", "store"):
            return self._exec_amx_ldst(kind, bits3, seg_base,
                                       addr32, start)
        # 0F38 49: LDTILECFG/STTILECFG (mem) and the mod=3 forms
        # TILERELEASE (NP /0 rm0) / TILEZERO (F2, reg = tmm, rm0)
        ridx, is_reg, rmv = self._decode_modrm(
            r_bit, x_bit, b_bit, seg_base, addr32)
        if kind == "zero":
            if not is_reg or rmv != 0:
                raise Trap("ud", start)
            self._tile_valid(ridx, start)
            self._tile_check_data(start)
            self.tmm[ridx][:] = bytes(1024)
            self.tile_start_row = 0
            return True
        if is_reg:
            if kind == "cfg" and ridx == 0 and rmv == 0:
                self._tile_release()      # TILERELEASE
                return True
            raise Trap("ud", start)
        if ridx != 0:
            raise Trap("ud", start)
        if kind == "cfg":                 # LDTILECFG (never #NM)
            cfg = self._tile_cfg_parse(self.read(rmv, 64), start)
            (self.tile_palette, self.tile_start_row,
             self.tile_rows, self.tile_colsb) = cfg
            for t in self.tmm:
                t[:] = bytes(1024)
        else:                             # STTILECFG (never #NM)
            self.write(rmv, self._tile_cfg_bytes())
        return True

    def _exec_amx_ldst(self, kind, bits3, seg_base, addr32, start):
        """TILELOADD/TILELOADDT1/TILESTORED: SIB addressing where
        base+disp is the row-0 address and the scaled index
        register is the row stride (no index -> stride 0).  Rows
        transfer from TILECFG.start_row; a fault mid-transfer
        leaves start_row at the faulting row for restart."""
        r_bit, x_bit, b_bit = bits3
        modrm = self._fetch1()
        mod, reg, rm = modrm >> 6, (modrm >> 3) & 7, modrm & 7
        if mod == 3 or rm != 4:           # SIB form is mandatory
            raise Trap("ud", start)
        sib = self._fetch1()
        scale, index, base = sib >> 6, (sib >> 3) & 7, sib & 7
        stride = 0
        if not (index == 4 and not x_bit):
            stride = (self.reg[REGS[index | (x_bit << 3)]]
                      << scale) & MASK64
        if base == 5 and mod == 0:
            membegin = self._fetch_int(4, signed=True) & MASK64
        else:
            membegin = self.reg[REGS[base | (b_bit << 3)]]
            if mod == 1:
                membegin += self._fetch_int(1, signed=True)
            elif mod == 2:
                membegin += self._fetch_int(4, signed=True)
        membegin = (membegin + seg_base) & MASK64
        if addr32:
            membegin &= 0xFFFFFFFF
        t = reg
        self._tile_valid(t, start, colsb_dword=True)
        rows, colsb = self.tile_rows[t], self.tile_colsb[t]
        if self.tile_start_row >= rows:
            raise Trap("ud", start)
        self._tile_check_data(start)
        first = self.tile_start_row
        if kind != "store":
            # zero_upper_rows(tdest, start): rows from the restart
            # row up are cleared before loading (rows below it
            # are preserved)
            for r in range(first, 16):
                self.tmm[t][r * 64:(r + 1) * 64] = bytes(64)
        for r in range(first, rows):
            addr = (membegin + r * stride) & MASK64
            try:
                if kind == "store":
                    self.write(addr, bytes(
                        self.tmm[t][r * 64:r * 64 + colsb]))
                else:
                    data = self.read(addr, colsb)
                    self.tmm[t][r * 64:r * 64 + colsb] = data
            except MemoryError:
                self.tile_start_row = r
                raise
        self.tile_start_row = 0
        return True

    def _exec_amx_tdp(self, kind, bits3, vvvv, start):
        """TDPBSSD/BSUD/BUSD/BUUD + TDPBF16PS: dest (ModRM.reg)
        += src1 (ModRM.rm) x src2 (VEX.vvvv).  C is M x N dwords,
        A is M rows of K dword groups, B is K rows of N dword
        groups; each group is 4 bytes (INT8) or a BF16 pair."""
        ridx, is_reg, rmv = self._decode_modrm(
            bits3[0], bits3[1], bits3[2], 0, False)
        if not is_reg:
            raise Trap("ud", start)
        dest, src1, src2 = ridx, rmv, vvvv
        if dest == src1 or dest == src2 or src1 == src2:
            raise Trap("ud", start)
        for t in (dest, src1, src2):
            self._tile_valid(t, start)
        if self.tile_rows[src1] != self.tile_rows[dest] \
                or self.tile_colsb[src1] % 4 \
                or self.tile_colsb[src1] // 4 != self.tile_rows[src2] \
                or self.tile_colsb[src2] != self.tile_colsb[dest] \
                or self.tile_colsb[dest] % 4:
            raise Trap("ud", start)
        self._tile_check_data(start)
        m_rows = self.tile_rows[dest]
        k_groups = self.tile_colsb[src1] // 4
        n_dwords = self.tile_colsb[dest] // 4
        a_tile, b_tile, c_tile = (self.tmm[src1], self.tmm[src2],
                                  self.tmm[dest])
        out = [bytearray(64) for _ in range(16)]
        for m in range(m_rows):
            for n in range(n_dwords):
                if kind == "bf16":
                    # two partial sums (low/high BF16 of each
                    # pair), k ascending, then temp0+temp1, then
                    # + dest: each step its own RNE/DAZ/FTZ FMA
                    temp = [0, 0]
                    for k in range(k_groups):
                        a_dword = struct.unpack_from(
                            "<I", a_tile, m * 64 + 4 * k)[0]
                        b_dword = struct.unpack_from(
                            "<I", b_tile, k * 64 + 4 * n)[0]
                        for half in (0, 1):
                            temp[half] = self._amx_bf16_fma(
                                temp[half],
                                (a_dword >> (16 * half)) & 0xFFFF,
                                (b_dword >> (16 * half)) & 0xFFFF)
                    total = self._amx_f32_add(temp[0], temp[1])
                    acc = struct.unpack_from(
                        "<I", c_tile, m * 64 + 4 * n)[0]
                    result = self._amx_f32_add(acc, total)
                else:
                    a_signed = kind in ("bssd", "bsud")
                    b_signed = kind in ("bssd", "busd")
                    total = struct.unpack_from(
                        "<i", c_tile, m * 64 + 4 * n)[0]
                    for k in range(k_groups):
                        for j in range(4):
                            av = a_tile[m * 64 + 4 * k + j]
                            bv = b_tile[k * 64 + 4 * n + j]
                            if a_signed and av >= 128:
                                av -= 256
                            if b_signed and bv >= 128:
                                bv -= 256
                            total += av * bv
                    result = total & 0xFFFFFFFF
                struct.pack_into("<I", out[m], 4 * n, result)
        for r in range(16):
            c_tile[r * 64:(r + 1) * 64] = out[r]
        self.tile_start_row = 0
        return True

    def _decode_vsib(self, r_bit, x_bit, b_bit, seg_base, addr32,
                     index_ext=0, disp_scale=1):
        """VSIB addressing (gather): returns (ridx, base_addr, index_reg,
        scale).  base_addr excludes the vector index contribution."""
        modrm = self._fetch1()
        mod, reg, rm = modrm >> 6, (modrm >> 3) & 7, modrm & 7
        ridx = reg | (r_bit << 3)
        if mod == 3:
            raise UnsupportedOpcode(modrm, self.rip, "VSIB mod=3")
        if rm != 4:
            raise UnsupportedOpcode(modrm, self.rip, "VSIB without SIB")
        sib = self._fetch1()
        scale = 1 << (sib >> 6)
        index_reg = ((sib >> 3) & 7) | (x_bit << 3) | index_ext
        base_reg = (sib & 7) | (b_bit << 3)
        if mod == 0 and (sib & 7) == 5:
            base = self._fetch_int(4, signed=True)
            base_addr = (self.rip + base) & MASK64
        else:
            base_addr = self.reg[REGS[base_reg]]
            if mod == 1:
                base_addr = (base_addr + self._fetch_int(1, signed=True)
                             * disp_scale) & MASK64
            elif mod == 2:
                base_addr = (base_addr + self._fetch_int(4, signed=True)) \
                    & MASK64
        if addr32:
            base_addr &= 0xFFFFFFFF
        return ridx, (base_addr + seg_base) & MASK64, index_reg, scale

    def _exec_gather_vex(self, op, bits3, w_bit, vex_l, vvvv,
                         seg_base, addr32, start):
        # 66 0F38 90 vpgatherdd/dq, 91 vpgatherqd/qq,
        # 92 vgatherdps/dpd, 93 vgatherqps/qpd; W selects index/elem size
        width = 256 if vex_l else 128
        ridx, base, index_reg, scale = self._decode_vsib(
            bits3[0], bits3[1], bits3[2], seg_base, addr32)
        index_bits = 64 if op in (0x91, 0x93) else 32
        elem_bits = 64 if w_bit else 32
        # destination/mask lane count follows the wider of the two
        count = width // max(index_bits, elem_bits) \
            if index_bits != elem_bits else width // elem_bits
        if index_bits == 32 and elem_bits == 64:
            count = width // 64
        if index_bits == 64 and elem_bits == 32:
            count = width // 64
        indices = self._lanes(self._ymm[index_reg] & ((1 << width) - 1),
                              width, index_bits, signed=True)
        mask = self._ymm[vvvv] & ((1 << width) - 1)
        dest = self._ymm[ridx] & ((1 << width) - 1)
        out = self._lanes(dest, width, elem_bits)
        mask_lanes = self._lanes(mask, width, elem_bits)
        for i in range(count):
            if (mask_lanes[i] >> (elem_bits - 1)) & 1:
                addr = (base + indices[i] * scale) & MASK64
                out[i] = self._read_int(addr, elem_bits // 8)
        result = self._pack_lanes(out, elem_bits, width)
        if width == 256:
            self._ymm[ridx] = result
        else:
            self._ymm[ridx] = result & ((1 << 128) - 1)
        self._ymm[vvvv] = 0               # mask register is cleared
        return True

    def _exec_kop(self, prefix, map_, op, bits3, w_bit, vex_l, vvvv,
                  seg_base, addr32, start):
        """AVX-512 mask-register ops (VEX-encoded).  Width from pp/W:
        b = 66/W0, w = none/W0, d = 66/W1, q = none/W1."""
        if map_ == 0x3A and op in (0x30, 0x31, 0x32, 0x33) \
                and prefix == 0x66:
            # kshiftr/kshiftl: 30/32 W0=b W1=w, 31/33 W0=d W1=q
            width = {(0x30, 0): 8, (0x30, 1): 16, (0x32, 0): 8,
                     (0x32, 1): 16, (0x31, 0): 32, (0x31, 1): 64,
                     (0x33, 0): 32, (0x33, 1): 64}[(op, w_bit)]
            ridx, is_reg, rmv = self._decode_modrm(
                bits3[0], bits3[1], bits3[2], seg_base, addr32,
                imm_len=1)
            imm = self._fetch1()
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            src = self.k[rmv & 7] & ((1 << width) - 1)
            if op in (0x32, 0x33):
                result = (src << imm) & ((1 << width) - 1) \
                    if imm < width else 0
            else:
                result = src >> imm if imm < width else 0
            self.k[ridx & 7] = result
            return True
        if map_ != 0x0F or op not in (0x41, 0x42, 0x44, 0x45, 0x46, 0x47,
                                      0x4A, 0x4B, 0x90, 0x91, 0x92, 0x93,
                                      0x98, 0x99):
            return False
        if op in (0x92, 0x93) and prefix == 0xF2:
            # kmovd (F2/W0) / kmovq (F2/W1) GPR forms; the
            # k/mem forms (90/91) encode d/q as 66/W1 and none/W1
            width = 64 if w_bit else 32
        elif prefix in (0, 0x66):
            width = {(0x66, 0): 8, (0, 0): 16, (0x66, 1): 32,
                     (0, 1): 64}[(prefix, w_bit)]
        else:
            return False
        mask = (1 << width) - 1
        ridx, is_reg, rmv = self._decode_modrm(
            bits3[0], bits3[1], bits3[2], seg_base, addr32)
        dest_k = ridx & 7
        if op in (0x41, 0x42, 0x45, 0x46, 0x47, 0x4A, 0x4B):
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            a = self.k[vvvv & 7] & mask
            b = self.k[rmv & 7] & mask
            result = {0x41: a & b, 0x42: ~a & b, 0x45: a | b,
                      0x46: ~(a ^ b), 0x47: a ^ b,
                      0x4A: a + b}[op] if op != 0x4B else \
                (a & ((1 << (width // 2)) - 1)) | \
                ((b & ((1 << (width // 2)) - 1)) << (width // 2))
            self.k[dest_k] = result & mask
            return True
        if op == 0x44:                    # knot
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            self.k[dest_k] = ~self.k[rmv & 7] & mask
            return True
        if op in (0x98, 0x99):            # kortest / ktest
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            a = self.k[dest_k] & mask
            b = self.k[rmv & 7] & mask
            if op == 0x98:
                self.zf = (a | b) == 0
                self.cf = (a | b) == mask
            else:
                self.zf = (a & b) == 0
                self.cf = (a & ~b & mask) == 0
            self.sf = self.of = self.pf = self.af = False
            return True
        if op == 0x90:                    # kmov k, r/m (k or mem)
            if is_reg:
                self.k[dest_k] = self.k[rmv & 7] & mask
            else:
                self.k[dest_k] = self._read_int(rmv, width // 8) & mask
            return True
        if op == 0x91:                    # kmov m, k
            if is_reg:
                return False
            self._write_int(rmv, self.k[dest_k] & mask, width // 8)
            return True
        if op == 0x92:                    # kmov k, r32/64
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            size = 8 if width == 64 else 4
            self.k[dest_k] = self._get_reg(rmv, size, True) & mask
            return True
        if op == 0x93:                    # kmov r32/64, k
            if not is_reg:
                raise UnsupportedOpcode(op, start, 'k-op mem form')
            size = 8 if width == 64 else 4
            self._set_reg(ridx, self.k[rmv & 7] & mask, size, True)
            return True
        return False

    # ---- x87 -----------------------------------------------------------------
    def _fpu_push(self, v):
        self.st.insert(0, float(v))
        del self.st[8:]

    def _fpu_pop(self):
        return self.st.pop(0) if self.st else 0.0

    def _fpu_top(self):
        return self.st[0] if self.st else 0.0

    def _fpu_compare(self, a, b, set_flags=False):
        if math.isnan(a) or math.isnan(b):
            c3 = c2 = c0 = 1
        elif a > b:
            c3 = c2 = c0 = 0
        elif a < b:
            c3, c2, c0 = 0, 0, 1
        else:
            c3, c2, c0 = 1, 0, 0
        self.fpu_sw = (self.fpu_sw & ~0x4500) | (c3 << 14) | (c2 << 10) \
            | (c0 << 8)
        if set_flags:
            self.zf = bool(c3)
            self.pf = bool(c2)
            self.cf = bool(c0)
            self.of = self.sf = self.af = False

    @staticmethod
    def _f80_decode(data):
        mant = int.from_bytes(data[:8], "little")
        exp = int.from_bytes(data[8:10], "little")
        sign = -1.0 if exp & 0x8000 else 1.0
        exp &= 0x7FFF
        if exp == 0x7FFF:
            return sign * (float("inf") if mant == (1 << 63)
                           else float("nan"))
        if exp == 0:
            return sign * math.ldexp(mant, -16382 - 63)
        return sign * math.ldexp(mant, exp - 16383 - 63)

    @staticmethod
    def _f80_encode(v):
        if math.isnan(v):
            return (1 << 63 | 1 << 62).to_bytes(8, "little") + b"\xff\x7f"
        sign = 0x8000 if math.copysign(1.0, v) < 0 else 0
        if math.isinf(v):
            return (1 << 63).to_bytes(8, "little") + \
                (sign | 0x7FFF).to_bytes(2, "little")
        if v == 0:
            return bytes(8) + sign.to_bytes(2, "little")
        mant, exp = math.frexp(abs(v))       # v = mant * 2^exp, mant in [.5,1)
        mant_int = int(round(mant * (1 << 64)))
        if mant_int >> 64:
            mant_int >>= 1
            exp += 1
        return mant_int.to_bytes(8, "little") + \
            (sign | (exp - 1 + 16383)).to_bytes(2, "little")

    def _exec_x87(self, op, start, seg_base, addr32):
        digit, is_reg, rmv = self._decode_modrm(0, 0, 0, seg_base, addr32)
        digit &= 7
        st = self.st

        def arith(kind, a, b):
            if kind == 0:
                return a + b
            if kind == 1:
                return a * b
            if kind == 4:
                return a - b
            if kind == 5:
                return b - a
            if kind == 6:
                return a / b if b != 0 else \
                    (float("nan") if a == 0 else
                     math.copysign(float("inf"), a)
                     * math.copysign(1.0, b))
            return b / a if a != 0 else \
                (float("nan") if b == 0 else
                 math.copysign(float("inf"), b) * math.copysign(1.0, a))

        def mem_float(size):
            data = self.read(rmv, size)
            if size == 4:
                return struct.unpack("<f", data)[0]
            if size == 8:
                return struct.unpack("<d", data)[0]
            return self._f80_decode(data)

        def mem_int(size):
            return _sext(self._read_int(rmv, size), size * 8)

        def store_int(size, trunc=False, pop=False):
            v = self._fpu_top()
            lo, hi = -(1 << (size * 8 - 1)), (1 << (size * 8 - 1)) - 1
            if math.isnan(v) or math.isinf(v):
                result = lo
            else:
                result = int(v) if trunc else round(v)
                if not lo <= result <= hi:
                    result = lo
            self._write_int(rmv, result, size)
            if pop:
                self._fpu_pop()

        if not is_reg:
            if op in (0xD8, 0xDC):            # fadd.. m32/m64
                src = mem_float(4 if op == 0xD8 else 8)
                if digit in (2, 3):
                    self._fpu_compare(self._fpu_top(), src)
                    if digit == 3:
                        self._fpu_pop()
                else:
                    if st:
                        st[0] = arith(digit, st[0], src)
                return
            if op in (0xDA, 0xDE):            # fiadd.. m32/m16
                src = float(mem_int(4 if op == 0xDA else 2))
                if digit in (2, 3):
                    self._fpu_compare(self._fpu_top(), src)
                    if digit == 3:
                        self._fpu_pop()
                elif st:
                    st[0] = arith(digit, st[0], src)
                return
            if op == 0xD9:
                if digit == 0:
                    self._fpu_push(mem_float(4))
                elif digit in (2, 3):
                    self._write_int(rmv, self._f32_bits(self._fpu_top()), 4)
                    if digit == 3:
                        self._fpu_pop()
                elif digit == 5:
                    self.fpu_cw = self._read_int(rmv, 2)
                elif digit == 7:
                    self._write_int(rmv, self.fpu_cw, 2)
                elif digit in (4, 6):         # fldenv/fstenv
                    if digit == 6:
                        self.write(rmv, bytes(28))
                else:
                    raise UnsupportedOpcode(op, start, f"x87 D9 /{digit}")
                return
            if op == 0xDB:
                if digit == 0:
                    self._fpu_push(float(mem_int(4)))
                elif digit in (1, 2, 3):
                    store_int(4, trunc=(digit == 1), pop=(digit != 2))
                elif digit == 5:
                    self._fpu_push(mem_float(10))
                elif digit == 7:
                    self.write(rmv, self._f80_encode(self._fpu_pop()))
                else:
                    raise UnsupportedOpcode(op, start, f"x87 DB /{digit}")
                return
            if op == 0xDD:
                if digit == 0:
                    self._fpu_push(mem_float(8))
                elif digit == 1:
                    store_int(8, trunc=True, pop=True)
                elif digit in (2, 3):
                    self._write_int(rmv, self._f64_bits(self._fpu_top()), 8)
                    if digit == 3:
                        self._fpu_pop()
                elif digit == 7:
                    self._write_int(rmv, self.fpu_sw, 2)
                elif digit in (4, 6):         # frstor/fsave
                    if digit == 6:
                        self.write(rmv, bytes(108))
                else:
                    raise UnsupportedOpcode(op, start, f"x87 DD /{digit}")
                return
            if op == 0xDF:
                if digit == 0:
                    self._fpu_push(float(mem_int(2)))
                elif digit in (1, 2, 3):
                    store_int(2, trunc=(digit == 1), pop=(digit != 2))
                elif digit == 5:
                    self._fpu_push(float(mem_int(8)))
                elif digit == 7:
                    store_int(8, pop=True)
                elif digit == 4:              # fbld
                    data = self.read(rmv, 10)
                    val = 0
                    for i in range(8, -1, -1):
                        val = val * 100 + (data[i] >> 4) * 10 + (data[i] & 15)
                    self._fpu_push(-val if data[9] & 0x80 else val)
                elif digit == 6:              # fbstp
                    v = int(round(self._fpu_pop()))
                    sign = 0x80 if v < 0 else 0
                    v = abs(v)
                    data = bytearray(10)
                    for i in range(9):
                        pair = v % 100
                        v //= 100
                        data[i] = ((pair // 10) << 4) | (pair % 10)
                    data[9] = sign
                    self.write(rmv, bytes(data))
                return
            raise UnsupportedOpcode(op, start, "x87 mem form")

        # register forms: rmv is ST(i)
        i = rmv & 7
        def sti():
            return st[i] if i < len(st) else 0.0

        if op == 0xD8:
            if digit in (2, 3):
                self._fpu_compare(self._fpu_top(), sti())
                if digit == 3:
                    self._fpu_pop()
            elif st:
                st[0] = arith(digit, st[0], sti())
            return
        if op == 0xDC:
            if digit in (2, 3):
                raise UnsupportedOpcode(op, start, "x87 DC reg /2,/3")
            if i < len(st):
                # DC forms: st(i) op st, with sub/div mnemonics swapped
                kind = {0: 0, 1: 1, 4: 5, 5: 4, 6: 7, 7: 6}[digit]
                st[i] = arith(kind, st[i], self._fpu_top())
            return
        if op == 0xDE:
            if digit == 3:                    # fcompp (DE D9)
                if i != 1:
                    raise UnsupportedOpcode(op, start, "x87 DE /3")
                a = self._fpu_pop()
                b = self._fpu_pop()
                self._fpu_compare(a, b)
                return
            if digit == 2:
                raise UnsupportedOpcode(op, start, "x87 DE /2")
            if i < len(st):
                kind = {0: 0, 1: 1, 4: 5, 5: 4, 6: 7, 7: 6}[digit]
                st[i] = arith(kind, st[i], self._fpu_top())
            self._fpu_pop()
            return
        if op == 0xD9:
            if digit == 0:
                self._fpu_push(sti())
            elif digit == 1:                  # fxch
                if st:
                    while len(st) <= i:
                        st.append(0.0)
                    st[0], st[i] = st[i], st[0]
            elif digit == 2 and i == 0:
                pass                          # fnop
            elif digit in (4, 5, 6, 7):
                self._x87_special(digit, i, start)
            else:
                raise UnsupportedOpcode(op, start, f"x87 D9 reg /{digit}")
            return
        if op in (0xDA, 0xDB):
            conds = {0xDA: (self.cf, self.zf, self.cf or self.zf,
                            self.pf),
                     0xDB: (not self.cf, not self.zf,
                             not self.cf and not self.zf, not self.pf)}
            if digit <= 3:                    # fcmovcc
                if conds[op][digit] and st:
                    st[0] = sti()
            elif op == 0xDA and digit == 5 and i == 1:    # fucompp
                a = self._fpu_pop()
                b = self._fpu_pop()
                self._fpu_compare(a, b)
            elif op == 0xDB and digit == 4 and i == 2:
                self.fpu_sw &= ~0x00FF        # fnclex
            elif op == 0xDB and digit == 4 and i == 3:
                self.st = []
                self.fpu_cw = 0x037F
                self.fpu_sw = 0               # fninit
            elif op == 0xDB and digit in (5, 6):
                self._fpu_compare(self._fpu_top(), sti(), set_flags=True)
            else:
                raise UnsupportedOpcode(op, start, f"x87 {op:02x} reg")
            return
        if op == 0xDD:
            if digit == 0:                    # ffree
                if i < len(st):
                    st[i] = 0.0
            elif digit in (2, 3):             # fst/fstp st(i)
                while len(st) <= i:
                    st.append(0.0)
                st[i] = self._fpu_top()
                if digit == 3:
                    self._fpu_pop()
            elif digit in (4, 5):             # fucom/fucomp
                self._fpu_compare(self._fpu_top(), sti())
                if digit == 5:
                    self._fpu_pop()
            else:
                raise UnsupportedOpcode(op, start, f"x87 DD reg /{digit}")
            return
        if op == 0xDF:
            if digit == 0:                    # ffreep
                self._fpu_pop()
            elif digit == 4 and i == 0:       # fnstsw ax
                self._set_reg(0, self.fpu_sw, 2)
            elif digit in (5, 6):             # fucomip/fcomip
                self._fpu_compare(self._fpu_top(), sti(), set_flags=True)
                self._fpu_pop()
            else:
                raise UnsupportedOpcode(op, start, f"x87 DF reg /{digit}")
            return
        raise UnsupportedOpcode(op, start, "x87")

    def _x87_special(self, digit, i, start):
        st = self.st
        byte = 0xC0 | (digit << 3) | i
        top = self._fpu_top()
        if byte == 0xE0:
            if st:
                st[0] = -st[0]
        elif byte == 0xE1:
            if st:
                st[0] = abs(st[0])
        elif byte == 0xE4:
            self._fpu_compare(top, 0.0)
        elif byte == 0xE5:                    # fxam (approximate)
            self.fpu_sw &= ~0x4500
            if math.isnan(top):
                self.fpu_sw |= 0x0100
            elif top == 0:
                self.fpu_sw |= 0x4000
            elif math.isinf(top):
                self.fpu_sw |= 0x0500
            else:
                self.fpu_sw |= 0x0400
            if math.copysign(1.0, top) < 0:
                self.fpu_sw |= 0x0200
        elif byte in (0xE8, 0xE9, 0xEA, 0xEB, 0xEC, 0xED, 0xEE):
            self._fpu_push({0xE8: 1.0, 0xE9: math.log2(10),
                            0xEA: 1.0 / math.log(2), 0xEB: math.pi,
                            0xEC: math.log10(2), 0xED: math.log(2),
                            0xEE: 0.0}[byte])
        elif byte == 0xF0:
            if st:
                st[0] = 2.0 ** top - 1.0
        elif byte in (0xF1, 0xF9):            # fyl2x / fyl2xp1
            a = self._fpu_pop()
            b = self._fpu_pop()
            arg = a if byte == 0xF1 else a + 1.0
            self._fpu_push(b * math.log2(arg) if arg > 0 else float("nan"))
        elif byte == 0xF2:                    # fptan
            if st:
                st[0] = math.tan(top)
            self._fpu_push(1.0)
        elif byte == 0xF3:                    # fpatan
            a = self._fpu_pop()
            b = self._fpu_pop()
            self._fpu_push(math.atan2(b, a))
        elif byte == 0xF4:                    # fxtract
            if top == 0 or math.isnan(top) or math.isinf(top):
                self._fpu_push(top)
            else:
                mant, exp = math.frexp(top)
                self._fpu_pop()
                self._fpu_push(float(exp - 1))
                self._fpu_push(mant * 2.0)
        elif byte in (0xF5, 0xF8):            # fprem1 / fprem
            if st and len(st) > 1 and st[1] != 0:
                st[0] = math.remainder(top, st[1]) if byte == 0xF5 \
                    else math.fmod(top, st[1])
        elif byte in (0xF6, 0xF7):            # fdecstp/fincstp: no-op model
            pass
        elif byte == 0xFA:
            if st:
                st[0] = math.sqrt(top) if top >= 0 else float("nan")
        elif byte == 0xFB:                    # fsincos
            if st:
                st[0] = math.sin(top)
            self._fpu_push(math.cos(top))
        elif byte == 0xFC:
            if st:
                st[0] = float(round(top))
        elif byte == 0xFD:                    # fscale
            if st and len(st) > 1:
                st[0] = top * (2.0 ** math.trunc(st[1]))
        elif byte == 0xFE:
            if st:
                st[0] = math.sin(top)
        elif byte == 0xFF:
            if st:
                st[0] = math.cos(top)
        else:
            raise UnsupportedOpcode(0xD9, start, f"x87 special {byte:02x}")

