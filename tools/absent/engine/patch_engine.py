#!/usr/bin/env python3
"""Changes three places in AmEngine (AbsentMotion 5.7.1, iOS) and puts lazy.c into unused bytes of the file.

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
PASSES = (0x66ad0, bytes.fromhex('dc230034'))
NOP = bytes.fromhex('1f2003d5')
LOAD, LOAD_CALL, FIND = 0x66084, 0x12d6c4, 0xa0fc0
FIND_FIRST = bytes.fromhex('ff8301d1')          # sub sp, sp, #0x60
CODE, CODE_END = 0x1677180, 0x1678000           # zeros between the last section and the end of __TEXT
STATE, STATE_END = 0x1d0c400, 0x1d10000         # zero-filled memory after the last section of __DATA
STUBS = {'cxx_delete': 0xe6ae40, 'cxx_new': 0xe6ae70, 'compare': 0xe6b53c, 'copy': 0xe6b554}


def branch(at, to, link):
    return struct.pack('<I', (0x94000000 if link else 0x14000000) | ((to - at) >> 2 & 0x3ffffff))


def build():
    with tempfile.TemporaryDirectory() as t:
        cc = ['clang', '-target', 'aarch64-none-elf', '-c']
        subprocess.run(cc + ['-Os', '-Wall', '-Werror', '-ffreestanding', '-fno-builtin', '-ffixed-x18', '-fno-stack-protector', '-mno-outline-atomics',
                             '-mgeneral-regs-only', '-fno-asynchronous-unwind-tables', '-fno-pic', '-o', t + '/lazy.o', HERE + '/lazy.c'], check=True)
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
    d = bytearray(data)

    def put(at, old, new):
        if bytes(d[at:at + len(old)]) != old or len(old) != len(new):
            raise SystemExit(f'unexpected bytes at {at:#x}: {bytes(d[at:at + len(old)]).hex()}')
        d[at:at + len(new)] = new
    code, sym = build()
    if CODE + len(code) > CODE_END:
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
    print(len(code), 'bytes of code,', sum(a != b for a, b in zip(data, out)), 'bytes differ,', hashlib.sha256(out).hexdigest())


if __name__ == '__main__':
    main()
