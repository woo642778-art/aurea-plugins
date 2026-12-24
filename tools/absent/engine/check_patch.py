#!/usr/bin/env python3
"""Runs the patched iOS engine code in an ARM emulator: the real call site of load, the real lookup with its real hash, and lazy.c between them.
Only the C library and load itself are stood in for.   check_patch.py AmEngine.patched"""
import random
import struct
import sys

from unicorn import UC_ARCH_ARM64, UC_HOOK_CODE, UC_HOOK_MEM_INVALID, UC_MODE_ARM, Uc
from unicorn.arm64_const import *  # noqa: F403

import patch_engine as P

IMG = 0x100000000
HEAP, STACK, END = 0x300000000, 0x400000000, 0x500000000
raw = open(sys.argv[1], 'rb').read()
print(P.choose(raw))
TEXT_END, DATA_END, DATA_FILE = P.CODE_END, P.STATE_END, 0x4c000 + 0x4f8000
u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
u.mem_map(IMG, TEXT_END, 5)                                    # __TEXT: read and execute only, as on the phone
u.mem_map(IMG + TEXT_END, DATA_END - TEXT_END, 3)            # data
u.mem_write(IMG, raw[:TEXT_END])
u.mem_write(IMG + TEXT_END, raw[TEXT_END:TEXT_END + DATA_FILE])
u.mem_map(HEAP, 0x8000000, 3)
u.mem_map(STACK, 0x100000, 3)
u.mem_map(END, 0x1000, 5)
u.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
top, live, loads, tables = [HEAP], {}, [], {}
R = [UC_ARM64_REG_X0 + i for i in range(29)]
r = lambda i: u.reg_read(R[i])  # noqa: E731
q = lambda a: struct.unpack('<Q', u.mem_read(a, 8))[0]  # noqa: E731


def new(n):
    a = top[0]
    top[0] += (n + 31) & ~15
    live[a] = n
    u.mem_write(a, b'\xAA' * n)
    return a


def put_str(a, s):
    if len(s) < 23:
        u.mem_write(a, s + bytes(23 - len(s)) + bytes([len(s)]))
    else:
        p = new(len(s) + 1)
        u.mem_write(p, s + b'\0')
        u.mem_write(a, struct.pack('<QQQ', p, len(s), len(s) + 1 | 1 << 63))
    return a


def get_str(a):
    k = u.mem_read(a + 23, 1)[0]
    return bytes(u.mem_read(q(a), q(a + 8))) if k >> 7 else bytes(u.mem_read(a, k))


def run(at, *args, x8=None):
    keep = {}
    for i in range(19, 29):
        keep[i] = random.getrandbits(64)
        u.reg_write(R[i], keep[i])
    for i, a in enumerate(args):
        u.reg_write(R[i], a)
    if x8 is not None:
        u.reg_write(R[8], x8)
    u.reg_write(UC_ARM64_REG_X18, 0x1818)
    sp = STACK + 0x80000
    u.reg_write(UC_ARM64_REG_SP, sp)
    u.reg_write(UC_ARM64_REG_X29, 0x2929)
    u.reg_write(UC_ARM64_REG_X30, END)
    u.emu_start(IMG + at, END, count=20_000_000)
    assert u.reg_read(UC_ARM64_REG_PC) == END and u.reg_read(UC_ARM64_REG_SP) == sp and u.reg_read(UC_ARM64_REG_X29) == 0x2929
    assert all(r(i) == v for i, v in keep.items()), 'a saved register changed'
    assert u.reg_read(UC_ARM64_REG_X18) == 0x1818, 'x18 belongs to the system'
    return r(0)


def back(v=None):
    if v is not None:
        u.reg_write(R[0], v)
    u.reg_write(UC_ARM64_REG_PC, u.reg_read(UC_ARM64_REG_X30))


def real_hash(s):
    a = new(len(s) + 1)
    u.mem_write(a, s)
    on[0] = False
    h = run(P.HASH, STACK + 0x100, a, len(s))
    on[0] = True
    return h


def table(runtime, names):
    """An unordered_map in the layout of the app's libc++: buckets, count, first node, size."""
    n = 1009
    b = new(n * 8)
    u.mem_write(b, bytes(n * 8))
    first = runtime + 16
    u.mem_write(runtime, struct.pack('<QQQQ', b, n, 0, len(names)))
    for s, h in names.items():
        node = new(0x100)
        u.mem_write(node + 8, struct.pack('<Q', h))
        put_str(node + 0x10, s)
        k = b + h % n * 8
        if q(k):
            u.mem_write(node, bytes(u.mem_read(q(k), 8)))
            u.mem_write(q(k), struct.pack('<Q', node))
        else:
            u.mem_write(node, struct.pack('<Q', q(first)))
            if q(first):
                u.mem_write(b + q(q(first) + 8) % n * 8, struct.pack('<Q', node))
            u.mem_write(first, struct.pack('<Q', node))
            u.mem_write(k, struct.pack('<Q', first))
    tables[runtime] = names


hashes, on, fail = {}, [True], set()


def hook(uc, at, size, _):
    at -= IMG
    if at == P.STUBS['cxx_new']:
        back(new(r(0)))
    elif at == P.STUBS['cxx_delete']:
        assert r(0) == 0 or live.pop(r(0), None) is not None, 'freed twice'
        back()
    elif at == P.STUBS['compare']:
        a, b = bytes(uc.mem_read(r(0), r(2))), bytes(uc.mem_read(r(1), r(2)))
        back((a > b) - (a < b) & 0xffffffffffffffff)
    elif at in (P.STUBS['copy'], P.COPY2):
        uc.mem_write(r(0), bytes(uc.mem_read(r(1), r(2))))
        back(r(0))
    elif at == P.STRLEN:
        n = 0
        while uc.mem_read(r(0) + n, 1)[0]:
            n += 1
        back(n)
    elif at == P.LOAD:
        ret, runtime, xml = r(8), r(0), get_str(r(1))
        i = xml.index(b'id="') + 4
        name = xml[i:xml.index(b'"', i)]
        loads.append((runtime, name, xml))
        if name in fail:
            put_str(ret, b'shader error: a long message that needs memory of its own')
        else:
            names = dict(tables.get(runtime, {}))
            names[name] = hashes[name]
            table(runtime, names)
            put_str(ret, b'ok')
        for i in (*range(1, 18),):
            uc.reg_write(R[i], 0xBAD0BAD0 + i)             # everything a call may change
        back(0xBAD)
    elif at == P.TEXT:                                    # jstring -> std::string, result through x8
        put_str(r(8), texts[r(0)])
        back()
    elif at == P.ANSWER:                                    # makes the answer for Kotlin
        a = new(64)
        uc.mem_write(a + 8, struct.pack('<Q', a + 32))
        back(a)


u.hook_add(UC_HOOK_CODE, hook, begin=IMG, end=IMG + TEXT_END)
u.hook_add(UC_HOOK_MEM_INVALID, lambda uc, t, a, s, v, _: print('bad memory access', t, hex(a), 'at', hex(uc.reg_read(UC_ARM64_REG_PC) - IMG)) or False)
texts = {}
HEAD = b"<?xml version='1.0' encoding='UTF-8' ?>\n"


def load_effect(engine, xml):
    """The whole of the app's own loadEffect(handle, xml)."""
    texts[77] = xml
    a = run(P.ENTRY, 0, 0, engine, 77)
    n = q(a + 8)
    return bytes(u.mem_read(n, 8)).split(b'\0')[0] if n else b''


def find(engine, name):
    a = put_str(new(24), name)
    x = run(P.FIND, engine + P.RUNTIME, a)
    return get_str(x + 0x10) if x else None


random.seed(5)
core = [b'absent.crop', b'absent.a-name-longer-than-twenty-two-characters']
lazy = [b'absent.x', b'absent.borisfx-sapphire-something-long'] + [b'absent.pack-%d' % i for i in range(3000)]
bad = b'absent.broken'
for s in core + lazy + [bad, b'absent.unknown']:
    hashes[s] = real_hash(s)
fail.add(bad)
engines = [new(0x400) for _ in range(3)]
for e in engines:
    u.mem_write(e, bytes(0x400))
xml = lambda s, m: HEAD + b'<effect id="' + s + b'" sksl="' + (P_MARK if m else b'') + b'uniform shader image;' + s * 9 + b'"><param/></effect>'  # noqa: E731
P_MARK = b'/*lazy*/'
for e in engines[:2]:
    loads.clear()
    for s in core:
        assert load_effect(e, xml(s, False))[:2] == b'ok'
    assert [x[1] for x in loads] == core and loads[0][0] == e + P.RUNTIME and loads[1][2] == xml(core[1], False)
    loads.clear()
    before = len(live)
    for s in lazy + [bad]:
        assert load_effect(e, xml(s, True)) == b'ok', s
    assert not loads
    print('texts kept for', len(lazy) + 1, 'effects, new blocks', len(live) - before - (len(lazy) + 1))
    for s in core:
        assert find(e, s) == s
    assert not loads
    for s in random.sample(lazy, 60) + lazy[:2]:
        n = len(loads)
        assert find(e, s) == s and find(e, s) == s
        assert len(loads) <= n + 1 and loads[-1][2] == xml(loads[-1][1], True)
    n = len(loads)
    for _ in range(3):
        assert find(e, bad) is None and find(e, b'absent.unknown') is None
    assert len(loads) <= n + 1
assert find(engines[2], lazy[0]) is None              # an engine that never got the effects keeps its answers
for odd in (b'', b'<', b'<effect id="', b'<effect id="x', b'<effect id="absent.q" sksl="', HEAD + b'<effect id="absent.q" sksl="/*laz', HEAD + b'<effect id="absent.q" remove="true"/>'):
    loads.clear()
    hashes.setdefault(b'absent.q', 1)
    a, res = put_str(new(24), odd), new(24)
    try:
        u.mem_write(res, bytes(24))
        run(P.LOAD_CALL + ((struct.unpack('<I', raw[P.LOAD_CALL:P.LOAD_CALL + 4])[0] & 0x3ffffff) << 2), engines[2] + P.RUNTIME, a, x8=res)
    except ValueError:                                 # the stand-in for load cannot read it, so it did arrive there
        loads.append(1)
    assert loads, odd
print('all checks passed')
