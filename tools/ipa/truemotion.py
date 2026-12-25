"""Turn the True Motion+ 2.9.4 app into parts that AUREA can load on demand.

  * the main executable becomes a dylib (AMHost.dylib): it holds NativeHost, the
    Swift side of the pickers, Photos, share sheet and collaboration,
  * AmApp asks AureaBundle for its home folder, so that its Documents/Media and
    AUREA's Documents/Media stay apart,
  * the empty iOS video downloader of AmApp reports itself as ready and hands
    over to the downloader of AureaBundle.

Nothing here touches signatures checks, accounts or licences. Every patch first
compares the bytes that are there; another version stops the build.
"""
import re
import struct
import zipfile

LC_SEGMENT_64, LC_LOAD_DYLINKER, LC_ID_DYLIB, LC_MAIN = 0x19, 0xE, 0xD, 0x80000028
LC_CHAINED, LC_LOAD_DYLIB, LC_CODE_SIGNATURE, LC_ENCRYPTION = 0x80000034, 0xC, 0x1D, 0x2C
MH_EXECUTE, MH_DYLIB = 2, 6
MH_PIE, MH_NO_REEXPORTED_DYLIBS = 0x200000, 0x100000
APP = "Payload/AbsentMotion.app/"


def commands(b):
    magic, _, _, kind, n, size, flags, _ = struct.unpack_from("<8I", b)
    if magic != 0xFEEDFACF:
        raise ValueError("not a thin 64-bit Mach-O")
    p, out = 32, []
    for _ in range(n):
        c, k = struct.unpack_from("<2I", b, p)
        out.append((c, bytes(b[p:p + k])))
        p += k
    if p != 32 + size:
        raise ValueError("load commands do not add up")
    return kind, flags, out


def segment(cmd):
    name = cmd[8:24].rstrip(b"\0").decode()
    va, vs, fo, fs = struct.unpack_from("<4Q", cmd, 24)
    return name, va, vs, fo, fs


def first_section(cmds):
    lo = None
    for c, d in cmds:
        if c == LC_SEGMENT_64:
            for s in range(struct.unpack_from("<I", d, 64)[0]):
                o = struct.unpack_from("<I", d, 72 + 80 * s + 48)[0]
                if o:
                    lo = min(lo or o, o)
    return lo


def write_commands(b, kind, flags, cmds):
    old = 32 + struct.unpack_from("<I", b, 20)[0]
    body = b"".join(d for _, d in cmds)
    if 32 + len(body) > first_section(cmds):
        raise ValueError("no room for the load commands")
    b[32:max(old, 32 + len(body))] = body + b"\0" * max(0, old - 32 - len(body))
    struct.pack_into("<I", b, 12, kind)
    struct.pack_into("<3I", b, 16, len(cmds), len(body), flags)


def chained(b, cmds):
    for c, d in cmds:
        if c == LC_CHAINED:
            return struct.unpack_from("<2I", d, 8)
    raise ValueError("no chained fixups")


def to_dylib(data, name):
    """MH_EXECUTE -> MH_DYLIB: drop __PAGEZERO, LC_MAIN and the dyld path, add an install name."""
    b = bytearray(data)
    kind, flags, cmds = commands(b)
    if kind != MH_EXECUTE:
        raise ValueError("not an executable")
    if segment(cmds[0][1])[0] != "__PAGEZERO":
        raise ValueError("the first segment is not __PAGEZERO")
    n = name.encode() + b"\0"
    n += b"\0" * (-len(n) % 8)
    ident = struct.pack("<6I", LC_ID_DYLIB, 24 + len(n), 24, 1, 0x10000, 0x10000) + n
    segs = [c for c in cmds[1:] if c[0] == LC_SEGMENT_64]
    rest = [c for c in cmds[1:] if c[0] not in (LC_SEGMENT_64, LC_MAIN, LC_LOAD_DYLINKER)]
    write_commands(b, MH_DYLIB, (flags & ~MH_PIE) | MH_NO_REEXPORTED_DYLIBS, segs + [(LC_ID_DYLIB, ident)] + rest)
    # The fixups list one entry per segment: take out the one of __PAGEZERO.
    off, _ = chained(b, cmds)
    starts = off + struct.unpack_from("<I", b, off + 4)[0]
    count = struct.unpack_from("<I", b, starts)[0]
    entries = list(struct.unpack_from(f"<{count}I", b, starts + 4))
    if count != len(segs) + 1 or entries[0]:
        raise ValueError("unexpected fixup table")
    struct.pack_into(f"<{count + 1}I", b, starts, count - 1, *entries[1:], 0)
    return bytes(b)


def rename_import(data, old, new):
    """Bind one imported function to a symbol of the same length in any loaded image."""
    if len(old) != len(new):
        raise ValueError("the names differ in length")
    b = bytearray(data)
    _, _, cmds = commands(b)
    off, _ = chained(b, cmds)
    _, _, imports, symbols, count, form, symform = struct.unpack_from("<7I", b, off)
    if form != 1 or symform:
        raise ValueError("unexpected import table")
    hit = 0
    for i in range(count):
        at = off + imports + 4 * i
        v = struct.unpack_from("<I", b, at)[0]
        s = off + symbols + (v >> 9)
        if b[s:b.index(b"\0", s)].decode() == old:
            b[s:s + len(new)] = new.encode()
            struct.pack_into("<I", b, at, (v & ~0xFF) | 0xFE)  # flat lookup
            hit += 1
    if hit != 1:
        raise ValueError(f"{old}: {hit} imports")
    return bytes(b)


def bl(at, to, link=True):
    d = to - at
    if d % 4 or abs(d) >= 1 << 27:
        raise ValueError("branch out of range")
    return (0x94000000 if link else 0x14000000) | (d >> 2 & 0x3FFFFFF)


def adr(at, to, reg=0):
    d = to - at
    if abs(d) >= 1 << 20:
        raise ValueError("adr out of range")
    return 0x10000000 | (d & 3) << 29 | (d >> 2 & 0x7FFFF) << 5 | reg


# AmApp 2.9.4, object NoVideoFetcher (the iOS stand-in): file offset == address.
AVAILABLE, INSTALLED, WARM_UP, INSTALL = 0x3053734, 0x3053770, 0x305381C, 0x40139D8
GET_CLASS, SEND, SEL_NAME = 0x4017E08, 0x4017E44, 0x40181BC


def hook_downloader(data):
    b = bytearray(data)

    def word(a):
        return struct.unpack_from("<I", b, a)[0]

    def put(a, old, new):
        if word(a) != old:
            raise ValueError(f"{a:#x}: found {word(a):#010x}, expected {old:#010x}; not True Motion+ 2.9.4")
        struct.pack_into("<I", b, a, new)

    put(AVAILABLE, 0x39406400, 0x52800020)   # available: ldrb w0, [x0, #0x19] -> mov w0, #1
    put(INSTALLED, 0x52800000, 0x52800020)   # installed: mov w0, #0 -> mov w0, #1
    # warmUp runs when the downloader page opens: adrp x8; ldr x8; cbnz x8, slow; adrp x0, Unit; add x0; str x0, [x3]; ret
    if word(WARM_UP + 0x14) != 0xF9000060 or word(WARM_UP + 0x18) != 0xD65F03C0:
        raise ValueError("warmUp is not where it was; not True Motion+ 2.9.4")
    # install() can no longer be reached (installed is true): its body holds the call out.
    a = INSTALL
    if word(a) != 0xD10103FF or word(a + 4) != 0xA9024FF4:
        raise ValueError("install is not where it was; not True Motion+ 2.9.4")
    text = b"ABTools\0openDownloader\0\0"
    code_len = 15 * 4
    cls, sel = a + code_len, a + code_len + 8
    code = [
        0xA9BE7BFD,              # stp x29, x30, [sp, #-0x20]!
        0x910003FD,              # mov x29, sp
        0xF9000BE3,              # str x3, [sp, #0x10]
        adr(a + 12, cls),        # adr x0, "ABTools"
        bl(a + 16, GET_CLASS),
        0xF9000FE0,              # str x0, [sp, #0x18]
        adr(a + 24, sel),        # adr x0, "openDownloader"
        bl(a + 28, SEL_NAME),
        0xAA0003E1,              # mov x1, x0
        0xF9400FE0,              # ldr x0, [sp, #0x18]   (nil is fine for objc_msgSend)
        bl(a + 40, SEND),
        0xF9400BE3,              # ldr x3, [sp, #0x10]
        0xA8C27BFD,              # ldp x29, x30, [sp], #0x20
        bl(a + 52, WARM_UP, False),
        0xD503201F,              # nop
    ]
    blob = struct.pack(f"<{len(code)}I", *code) + text
    if len(blob) > 120:
        raise ValueError("the call out does not fit")
    b[a:a + len(blob)] = blob
    # the slot of warmUp in the interface table: point it at the call out
    slot = 0x502B330 + 8 * 12
    v = struct.unpack_from("<Q", b, slot)[0]
    if v & 0xFFFFFFFFF != WARM_UP:
        raise ValueError("the interface table is not where it was; not True Motion+ 2.9.4")
    struct.pack_into("<Q", b, slot, (v & ~0xFFFFFFFFF) | INSTALL)
    return bytes(b)


def check(data):
    """The rules dyld applies to a dylib before it maps one, plus a walk over every fixup chain."""
    b = data
    kind, flags, cmds = commands(b)
    assert kind == MH_DYLIB, "not a dylib"
    kinds = [c for c, _ in cmds]
    assert kinds.count(LC_ID_DYLIB) == 1 and LC_MAIN not in kinds and LC_LOAD_DYLINKER not in kinds
    assert all(len(d) % 8 == 0 for _, d in cmds)
    segs = [segment(d) for c, d in cmds if c == LC_SEGMENT_64]
    assert segs[0][0] == "__TEXT" and segs[0][3] == 0, "__TEXT does not start the file"
    assert segs[-1][0] == "__LINKEDIT"
    va, fo = segs[0][1], 0
    for name, a, vs, o, fs in segs:
        assert a % 0x4000 == 0 and o % 0x4000 == 0 and a >= va and (o >= fo or not fs) and fs <= vs, name
        va, fo = a + vs, o + fs
    assert fo <= len(b)
    for c, d in cmds:
        if c == LC_ENCRYPTION:
            assert struct.unpack_from("<I", d, 16)[0] == 0, "encrypted"
    off, size = chained(b, cmds)
    ver, so, io, sy, count, form, _ = struct.unpack_from("<7I", b, off)
    assert ver == 0 and form == 1
    libs = sum(c in (LC_LOAD_DYLIB, 0x80000018, 0x8000001F, 0x80000023) for c in kinds)
    names = []
    for i in range(count):
        v = struct.unpack_from("<I", b, off + io + 4 * i)[0]
        o = v & 0xFF
        assert o <= libs or o >= 0xFD, f"import {i}: library {o} of {libs}"
        s = off + sy + (v >> 9)
        names.append((bytes(b[s:b.index(b"\0", s)]).decode(), o - 256 if o > 0xF0 else o))
    n = struct.unpack_from("<I", b, off + so)[0]
    assert n == len(segs), "fixups and segments differ"
    base, binds, rebases = segs[0][1], 0, 0
    top = max(a + vs for _, a, vs, _, _ in segs) - base
    for i in range(n):
        k = struct.unpack_from("<I", b, off + so + 4 + 4 * i)[0]
        if not k:
            continue
        st = off + so + k
        sz, page, pf, seg_off = struct.unpack_from("<IHHQ", b, st)
        pages = struct.unpack_from("<H", b, st + 20)[0]
        assert seg_off == segs[i][1] - base, f"{segs[i][0]}: fixups are for another segment"
        assert pf in (2, 6)
        for g in range(pages):
            at = struct.unpack_from("<H", b, st + 22 + 2 * g)[0]
            if at == 0xFFFF:
                continue
            p = segs[i][3] + g * page + at
            while True:
                v = struct.unpack_from("<Q", b, p)[0]
                if v >> 63:
                    assert v & 0xFFFFFF < count
                    binds += 1
                else:
                    t = (v & 0xFFFFFFFFF) - (0 if pf == 6 else base)
                    assert 0 <= t < top
                    rebases += 1
                nx = v >> 51 & 0xFFF
                if not nx:
                    break
                p += 4 * nx
                assert p < segs[i][3] + (g + 1) * page
    return {"binds": binds, "rebases": rebases, "imports": names}


def thumbnail(data):
    """A preview picture of the effect browser at 128 pixels; the browser shows them smaller."""
    import io

    from PIL import Image
    m = Image.open(io.BytesIO(data))
    if m.format not in ("WEBP", "AVIF") or max(m.size) <= 128:
        return data
    frames, times = [], []
    count = getattr(m, "n_frames", 1)
    side = 112 if count > 1 else 128
    for k in range(0, count, 2):  # moving ones at half the rate
        m.seek(k)
        f = m.convert("RGBA" if "A" in m.mode else "RGB")
        f.thumbnail((side, side), Image.LANCZOS)
        frames.append(f)
        times.append(m.info.get("duration", 40) * 2)
    b = io.BytesIO()
    more = {"save_all": True, "append_images": frames[1:], "duration": times, "loop": 0} if len(frames) > 1 else {}
    if m.format == "WEBP":
        more["method"] = 6
    frames[0].save(b, m.format, quality=35 if len(frames) > 1 else 50, **more)
    return min(data, b.getvalue(), key=len)


def parts(ipa, small=False):
    """{path in Aurea.app: (bytes, mode)}. small: help and effect names in English and Korean only, preview pictures at 128 pixels."""
    out = {}
    with zipfile.ZipFile(ipa) as z:
        for i in z.infolist():
            n = i.filename
            if n.endswith("/") or not n.startswith(APP):
                continue
            n = n[len(APP):]
            if n.startswith("assets/whats-new/") or "_CodeSignature/" in n:
                continue  # the notes would open as a pop-up on the first start
            if small and (re.match(r"assets/help/(?!ko/|assets/)[a-z]{2,3}(-\w+)?/", n) or re.match(r"assets/effects/i18n/(?!(ko|en)\b)", n)):
                continue
            if n == "AbsentMotion":
                d = to_dylib(z.read(i), "@rpath/AMHost.dylib")
                check(d)
                out["Frameworks/AMHost.dylib"] = (d, 0o100755)
            elif n == "Frameworks/AmApp.framework/AmApp":
                d = hook_downloader(rename_import(z.read(i), "_NSHomeDirectory", "_ABHomeDirectory"))
                assert ("_ABHomeDirectory", -2) in check(d)["imports"]
                out[n] = (d, 0o100755)
            elif n.startswith(("Frameworks/", "assets/", "res/", "samples/")):
                d = z.read(i)
                if small and n.startswith("assets/effects/thumb/"):
                    d = thumbnail(d)
                if n == "Frameworks/AmEngine.framework/AmEngine":
                    check(d)
                out[n] = (d, 0o100755 if d[:4] == b"\xcf\xfa\xed\xfe" else 0o100644)
    for need in ("Frameworks/AMHost.dylib", "Frameworks/AmApp.framework/AmApp", "Frameworks/AmEngine.framework/AmEngine"):
        if need not in out:
            raise ValueError(f"{need} is missing")
    return out
