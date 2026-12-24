#!/usr/bin/env python3
"""Changes three places in AmEngine (iOS: AbsentMotion 5.7.1 or True Motion v2.9, v2.9.4) and puts lazy.c into unused bytes of the file.

  1. built-in effects may have passes, repeat and when, as added effects do   (one branch becomes nop)
  2. the one call of EffectRuntime::load goes through lazy_load
  3. the lookup behind EffectRuntime::find goes through lazy_find

  patch_engine.py AmEngine out
Needs clang and ld.lld. Every byte that is replaced is compared first; another version of the engine is refused.
"""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
NOP = bytes.fromhex('1f2003d5')
FIND_FIRST = bytes.fromhex('ff8301d1')          # sub sp, sp, #0x60
# CODE: zeros between the last section and the end of __TEXT.   STATE: zero-filled memory after the last section of __DATA
# HASH, COPY2, STRLEN, TEXT, ANSWER, ENTRY and RUNTIME are for check_patch.py only
BUILDS = {
    'AbsentMotion 5.7.1': dict(
        SIZE=29215208, PASSES=(0x66ad0, bytes.fromhex('dc230034')), LOAD=0x66084, LOAD_CALL=0x12d6c4, FIND=0xa0fc0,
        CODE=0x1677180, CODE_END=0x1678000, STATE=0x1d0c400, STATE_END=0x1d10000, BUCKETS=1024,
        STUBS={'cxx_delete': 0xe6ae40, 'cxx_new': 0xe6ae70, 'compare': 0xe6b53c, 'copy': 0xe6b554},
        HASH=0x9eda0, COPY2=0xe6b548, STRLEN=0xe6bac4, TEXT=0x12cb50, ANSWER=0x145ef4, ENTRY=0x12d674, RUNTIME=0x80),
    'True Motion v2.9': dict(
        SIZE=29578856, PASSES=(0x84324, bytes.fromhex('34230034')), LOAD=0x828fc, LOAD_CALL=0x161a08, FIND=0xc4cc4,
        CODE=0x16cd980, CODE_END=0x16d0000, STATE=0x201e900, STATE_END=0x2020000, BUCKETS=512,
        STUBS={'cxx_delete': 0xed49e0, 'cxx_new': 0xed4a10, 'compare': 0xed50f4, 'copy': 0xed510c},
        HASH=0xbf654, COPY2=0xed5100, STRLEN=0xed56b8, TEXT=0x1611ec, ANSWER=0x179d40, ENTRY=0x1619b8, RUNTIME=0xb0),
    'True Motion v2.9.4': dict(
        SIZE=29595472, PASSES=(0x84534, bytes.fromhex('34230034')), LOAD=0x82b0c, LOAD_CALL=0x163d60, FIND=0xc5210,
        CODE=0x16d0600, CODE_END=0x16d4000, STATE=0x2022900, STATE_END=0x2024000, BUCKETS=512,
        STUBS={'cxx_delete': 0xed7570, 'cxx_new': 0xed75a0, 'compare': 0xed7c84, 'copy': 0xed7c9c},
        HASH=0xbfbc8, COPY2=0xed7c90, STRLEN=0xed8248, TEXT=0x163544, ANSWER=0x17c5d8, ENTRY=0x163d10, RUNTIME=0xb0),
}


def choose(data):
    """Sets the addresses of the build that `data` is."""
    for name, b in BUILDS.items():
        if len(data) == b['SIZE']:
            globals().update(b)
            return name
    raise SystemExit(f'unknown engine, {len(data)} bytes')


def branch(at, to, link):
    return struct.pack('<I', (0x94000000 if link else 0x14000000) | ((to - at) >> 2 & 0x3ffffff))


def build():
    with tempfile.TemporaryDirectory() as t:
        cc = ['clang', '-target', 'aarch64-none-elf', '-c']
        subprocess.run(cc + ['-Os', '-Wall', '-Werror', '-ffreestanding', '-fno-builtin', '-ffixed-x18', '-fno-stack-protector', '-mno-outline-atomics',
                             '-mgeneral-regs-only', '-fno-asynchronous-unwind-tables', '-fno-pic', f'-DBUCKETS={BUCKETS}', '-o', t + '/lazy.o', HERE + '/lazy.c'], check=True)
        subprocess.run(cc + ['-o', t + '/bridge.o', HERE + '/bridge.s'], check=True)
        open(t + '/map.ld', 'w').write('SECTIONS { . = %#x; .text : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) } }' % CODE)
        names = dict(STUBS, state=STATE, engine_load=LOAD, engine_find_rest=FIND + 4)
        subprocess.run(['ld.lld', '--no-undefined', '-T', t + '/map.ld', '-o', t + '/lazy.elf', t + '/bridge.o', t + '/lazy.o'] +
                       [f'--defsym={k}={v:#x}' for k, v in names.items()], check=True)
        subprocess.run(['llvm-objcopy', '-O', 'binary', '--only-section=.text', t + '/lazy.elf', t + '/lazy.bin'], check=True)
        out = subprocess.run(['llvm-nm', t + '/lazy.elf'], check=True, capture_output=True, text=True).stdout
        sym = {x.split()[2]: int(x.split()[0], 16) for x in out.splitlines()}
        left = subprocess.run(['llvm-readelf', '-SW', t + '/lazy.elf'], check=True, capture_output=True, text=True).stdout
        if any(x in left for x in ('.data', '.bss', '.got')):
            raise SystemExit('the code may not have data of its own:\n' + left)
        return open(t + '/lazy.bin', 'rb').read(), sym


def patch(data):
    choose(data)
    d = bytearray(data)

    def put(at, old, new):
        if bytes(d[at:at + len(old)]) != old or len(old) != len(new):
            raise SystemExit(f'unexpected bytes at {at:#x}: {bytes(d[at:at + len(old)]).hex()}')
        d[at:at + len(new)] = new
    code, sym = build()
    if CODE + len(code) > CODE_END or STATE + 8 + 8 * 32 + 8 * BUCKETS > STATE_END:
        raise SystemExit('no room')
    put(*PASSES, NOP)
    put(CODE, bytes(CODE_END - CODE), code + bytes(CODE_END - CODE - len(code)))
    put(LOAD_CALL, branch(LOAD_CALL, LOAD, True), branch(LOAD_CALL, sym['enter_load'], True))
    put(FIND, FIND_FIRST, branch(FIND, sym['enter_find'], False))
    return bytes(d), code, sym


def main():
    data = open(sys.argv[1], 'rb').read()
    out, code, sym = patch(data)
    open(sys.argv[2], 'wb').write(out)
    print(choose(data) + ':', len(code), 'bytes of code,', sum(a != b for a, b in zip(data, out)), 'bytes differ,', hashlib.sha256(out).hexdigest())


if __name__ == '__main__':
    main()
