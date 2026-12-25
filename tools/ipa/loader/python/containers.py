"""Containers without ffmpeg: iOS has none, and AVFoundation refuses some of these.

  remux(ts, mp4)          MPEG-TS (H.264 + AAC, what HLS streams use) to MP4
  join(video, audio, mp4) the picture of one MP4 and the sound of another, plain or
                          fragmented (DASH), into one plain MP4
Nothing is re-encoded.
"""
import os
import struct

RATES = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350)
WRAP = 1 << 33


class Unsupported(Exception):
    pass


def is_ts(path):
    with open(path, 'rb') as f:
        head = f.read(188 * 3 + 1)
    return len(head) > 188 * 2 and head[0] == head[188] == head[376 if len(head) > 376 else 0] == 0x47


def _stamp(b, i):
    return (b[i] >> 1 & 7) << 30 | b[i + 1] << 22 | (b[i + 2] >> 1) << 15 | b[i + 3] << 7 | b[i + 4] >> 1


def _pes(path):
    """Yields (kind, pts, dts, payload) with kind 'v' or 'a'."""
    pmt, kinds, open_ = None, {}, {}

    def close(pid):
        parts = open_.pop(pid, None)
        if not parts:
            return None
        b = b''.join(parts)
        if len(b) < 9 or b[:3] != b'\0\0\1':
            return None
        flags, n = b[7], b[8]
        if not flags & 0x80:
            return None
        pts = _stamp(b, 9)
        dts = _stamp(b, 14) if flags & 0x40 else pts
        size = b[4] << 8 | b[5]
        return kinds[pid], pts, dts, b[9 + n:6 + size] if size and kinds[pid] == 'a' else b[9 + n:]

    with open(path, 'rb') as f:
        while True:
            block = f.read(188 * 4096)
            if not block:
                break
            for o in range(0, len(block) - 187, 188):
                if block[o] != 0x47:
                    raise Unsupported('lost the packet rhythm')
                h1, h2, h3 = block[o + 1], block[o + 2], block[o + 3]
                if not h3 & 0x10 or h1 & 0x80:
                    continue
                pid, start = (h1 & 0x1F) << 8 | h2, h1 & 0x40
                p = o + 4
                if h3 & 0x20:
                    p += 1 + block[p]
                e = o + 188
                if p >= e:
                    continue
                if pid in kinds:
                    if start:
                        done = close(pid)
                        open_[pid] = [block[p:e]]
                        if done:
                            yield done
                    elif pid in open_:
                        open_[pid].append(block[p:e])
                elif start and pid == 0 and pmt is None:
                    s = block[p + 1 + block[p]:e]
                    for i in range(8, 3 + ((s[1] & 15) << 8 | s[2]) - 4, 4):
                        if s[i] << 8 | s[i + 1]:
                            pmt = (s[i + 2] & 0x1F) << 8 | s[i + 3]
                            break
                elif start and pid == pmt and not kinds:
                    s = block[p + 1 + block[p]:e]
                    end = min(3 + ((s[1] & 15) << 8 | s[2]) - 4, len(s) - 4)
                    i = 12 + ((s[10] & 15) << 8 | s[11])
                    while i < end:
                        kind = {0x1B: 'v', 0x0F: 'a'}.get(s[i])
                        if s[i] in (0x24, 0x03, 0x04, 0x11, 0x81):
                            raise Unsupported(f'stream type {s[i]:#x}')
                        if kind and kind not in kinds.values():
                            kinds[(s[i + 1] & 0x1F) << 8 | s[i + 2]] = kind
                        i += 5 + ((s[i + 3] & 15) << 8 | s[i + 4])
                    if not kinds:
                        raise Unsupported('no H.264 or AAC in the stream')
    for pid in list(kinds):
        done = close(pid)
        if done:
            yield done


def _nals(b):
    p = b.find(b'\0\0\1')
    while p >= 0:
        q = b.find(b'\0\0\1', p + 3)
        n = b[p + 3:q if q >= 0 else len(b)].rstrip(b'\0') if q >= 0 else b[p + 3:]
        if n:
            yield n
        p = q


class _Bits:
    def __init__(self, b):
        self.v, self.n, self.i = int.from_bytes(b, 'big'), len(b) * 8, 0

    def u(self, k):
        self.i += k
        return self.v >> self.n - self.i & (1 << k) - 1

    def ue(self):
        z = 0
        while not self.u(1):
            z += 1
            if z > 32:
                raise Unsupported('bad SPS')
        return (1 << z) - 1 + (self.u(z) if z else 0)

    def se(self):
        v = self.ue()
        return (v + 1) // 2 if v & 1 else -(v // 2)


def _size(sps):
    b = _Bits(sps[1:].replace(b'\0\0\3', b'\0\0'))
    profile = b.u(8)
    b.u(16)
    b.ue()
    chroma = 1
    if profile in (100, 110, 122, 244, 44, 83, 86, 118, 128):
        chroma = b.ue()
        if chroma == 3:
            b.u(1)
        b.ue(), b.ue(), b.u(1)
        if b.u(1):
            for i in range(8 if chroma != 3 else 12):
                if b.u(1):
                    last = nxt = 8
                    for _ in range(16 if i < 6 else 64):
                        if nxt:
                            nxt = (last + b.se()) % 256
                        last = nxt or last
    b.ue()
    kind = b.ue()
    if kind == 0:
        b.ue()
    elif kind == 1:
        b.u(1), b.se(), b.se()
        for _ in range(b.ue()):
            b.se()
    b.ue(), b.u(1)
    w, h = (b.ue() + 1) * 16, b.ue() + 1
    frame = b.u(1)
    h *= 16 * (2 - frame)
    if not frame:
        b.u(1)
    b.u(1)
    if b.u(1):
        cx, cy = (2 if chroma in (1, 2) else 1), (2 if chroma == 1 else 1) * (2 - frame)
        l, r, t, m = b.ue(), b.ue(), b.ue(), b.ue()
        w, h = w - (l + r) * cx, h - (t + m) * cy
    return w, h


def _box(kind, *parts):
    body = b''.join(parts)
    return struct.pack('>I4s', 8 + len(body), kind) + body


def _full(kind, version, flags, *parts):
    return _box(kind, struct.pack('>I', version << 24 | flags), *parts)


def _runs(values):
    out = []
    for v in values:
        if out and out[-1][1] == v:
            out[-1][0] += 1
        else:
            out.append([1, v])
    return out


def _desc(tag, body):
    return bytes((tag, len(body))) + body


MATRIX = struct.pack('>9i', 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)


def _trak(number, t, movie):
    """t: kind, entry (stsd body), scale, durations, shifts, keys (None: all), sizes, offsets,
    chunks (samples in each), delay (seconds), skip (media units), wh (two 16.16), matrix"""
    video, length = t['kind'] == 'v', sum(t['durations'])
    wait = round(t['delay'] * movie)
    end, clock = length, length
    if t['shifts']:
        for d, x in zip(reversed(t['durations'][-64:]), reversed(t['shifts'][-64:])):
            end, clock = max(end, clock + x), clock - d
    shown = max(0, end - t['skip']) * movie // t['scale']
    tkhd = _full(b'tkhd', 0, 3, struct.pack('>IIIII8xhhH2x', 0, 0, number, 0, shown + wait, 0, 0, 0 if video else 0x100),
                 t.get('matrix') or MATRIX, struct.pack('>II', *t.get('wh', (0, 0))))
    edits = [struct.pack('>IiI', wait, -1, 0x10000)] if wait else []
    edits.append(struct.pack('>IiI', shown, t['skip'], 0x10000))
    edts = _box(b'edts', _full(b'elst', 0, 0, struct.pack('>I', len(edits)), *edits))
    tables = [_full(b'stsd', 0, 0, struct.pack('>I', 1), t['entry'])]
    r = _runs(t['durations'])
    tables.append(_full(b'stts', 0, 0, struct.pack('>I', len(r)), *(struct.pack('>II', *x) for x in r)))
    if any(t['shifts'] or ()):
        r = _runs(t['shifts'])
        tables.append(_full(b'ctts', 1, 0, struct.pack('>I', len(r)), *(struct.pack('>Ii', *x) for x in r)))
    if t['keys'] is not None:
        tables.append(_full(b'stss', 0, 0, struct.pack('>I', len(t['keys'])), struct.pack(f">{len(t['keys'])}I", *t['keys'])))
    r, last = [], None
    for i, n in enumerate(t['chunks']):
        if n != last:
            r.append(struct.pack('>III', i + 1, n, 1))
            last = n
    tables.append(_full(b'stsc', 0, 0, struct.pack('>I', len(r)), *r))
    tables.append(_full(b'stsz', 0, 0, struct.pack('>II', 0, len(t['sizes'])), struct.pack(f">{len(t['sizes'])}I", *t['sizes'])))
    tables.append(_full(b'co64', 0, 0, struct.pack('>I', len(t['offsets'])), struct.pack(f">{len(t['offsets'])}Q", *t['offsets'])))
    head = _full(b'vmhd', 0, 1, bytes(8)) if video else _full(b'smhd', 0, 0, bytes(4))
    mdia = _box(b'mdia', _full(b'mdhd', 1, 0, struct.pack('>QQIQHH', 0, 0, t['scale'], length, 0x55C4, 0)),
                _full(b'hdlr', 0, 0, struct.pack('>I4s12x', 0, b'vide' if video else b'soun'), b'Video\0' if video else b'Sound\0'),
                _box(b'minf', head, _box(b'dinf', _full(b'dref', 0, 0, struct.pack('>I', 1), _full(b'url ', 0, 1))), _box(b'stbl', *tables)))
    return _box(b'trak', tkhd, edts, mdia), shown + wait


def _start(f):
    f.write(_box(b'ftyp', b'isom\0\0\2\0isomiso2mp41'))
    at = f.tell()
    f.write(struct.pack('>I4sQ', 1, b'mdat', 0))
    return at


def _finish(f, mdat, tracks):
    end = f.tell()
    made = [_trak(i + 1, t, 1000) for i, t in enumerate(tracks)]
    mvhd = _full(b'mvhd', 0, 0, struct.pack('>IIIIIH10x', 0, 0, 1000, max(m[1] for m in made), 0x10000, 0x100), MATRIX, bytes(24),
                 struct.pack('>I', len(tracks) + 1))
    f.write(_box(b'moov', mvhd, *(m[0] for m in made)))
    f.seek(mdat + 8)
    f.write(struct.pack('>Q', end - mdat))


def remux(source, target):
    v = {'kind': 'v', 'scale': 90000, 'dts': [], 'pts': [], 'sizes': [], 'offsets': [], 'chunks': [], 'keys': [], 'sps': None, 'pps': None}
    a = {'kind': 'a', 'shifts': None, 'keys': None, 'sizes': [], 'offsets': [], 'chunks': [], 'first': None, 'config': None}
    base, rest = None, b''

    def line(stamp):  # 33-bit clock made continuous around the first stamp
        return (stamp - base + WRAP // 2) % WRAP - WRAP // 2

    with open(target, 'wb') as f:
        mdat = _start(f)
        for kind, pts, dts, data in _pes(source):
            if base is None:
                base = dts
            if kind == 'v':
                key, out = False, []
                for n in _nals(data):
                    k = n[0] & 31
                    if k == 7:
                        v['sps'] = v['sps'] or n
                    elif k == 8:
                        v['pps'] = v['pps'] or n
                    elif k != 9:
                        key = key or k == 5
                        out.append(struct.pack('>I', len(n)) + n)
                if not out or not v['sps'] or not v['sizes'] and not key:
                    continue
                sample = b''.join(out)
                d = line(dts)
                if v['dts'] and d <= v['dts'][-1]:
                    d = v['dts'][-1] + 1
                v['dts'].append(d)
                v['pts'].append(max(line(pts), d))
                if key:
                    v['keys'].append(len(v['dts']))
                v['offsets'].append(f.tell())
                v['sizes'].append(len(sample))
                v['chunks'].append(1)
                f.write(sample)
                continue
            data, i, frames = rest + data, 0, []
            while i + 7 <= len(data):
                if data[i] != 0xFF or data[i + 1] & 0xF6 != 0xF0:
                    i += 1
                    continue
                n = (data[i + 3] & 3) << 11 | data[i + 4] << 3 | data[i + 5] >> 5
                if n < 7:
                    i += 1
                    continue
                if i + n > len(data):
                    break
                if not a['config']:
                    rate = data[i + 2] >> 2 & 15
                    if rate >= len(RATES):
                        raise Unsupported('AAC rate')
                    channels = (data[i + 2] & 1) << 2 | data[i + 3] >> 6
                    a['scale'], a['channels'] = RATES[rate], channels or 2
                    a['config'] = struct.pack('>H', ((data[i + 2] >> 6) + 1) << 11 | rate << 7 | channels << 3)
                frames.append(data[i + (7 if data[i + 1] & 1 else 9):i + n])
                i += n
            rest = data[i:]
            if frames:
                if a['first'] is None:
                    a['first'] = line(pts)
                a['offsets'].append(f.tell())
                a['chunks'].append(len(frames))
                a['sizes'] += [len(x) for x in frames]
                f.write(b''.join(frames))
        tracks = []
        if v['sizes']:
            if not v['pps']:
                raise Unsupported('no PPS')
            step = [y - x for x, y in zip(v['dts'], v['dts'][1:])]
            v['durations'] = step + [sorted(step)[len(step) // 2] if step else 3000]
            v['shifts'] = [p - d for p, d in zip(v['pts'], v['dts'])]
            w, h = _size(v['sps'])
            sps, pps = v['sps'], v['pps']
            avcc = b'\1' + sps[1:4] + b'\xff\xe1' + struct.pack('>H', len(sps)) + sps + b'\1' + struct.pack('>H', len(pps)) + pps
            if sps[1] in (100, 110, 122, 144):
                avcc += b'\xfd\xf8\xf8\0'
            v['entry'] = _box(b'avc1', struct.pack('>6xH16xHHII4xH32xHh', 1, w, h, 0x480000, 0x480000, 1, 24, -1), _box(b'avcC', avcc))
            v['wh'], v['first'] = (w << 16, h << 16), min(v['pts'])
            v['skip'] = v['first'] - v['dts'][0]
            tracks.append(v)
        if a['sizes']:
            es = _desc(3, struct.pack('>HB', len(tracks) + 1, 0) + _desc(4, struct.pack('>BB3xII', 0x40, 0x15, 0, 0) + _desc(5, a['config'])) + _desc(6, b'\2'))
            a['entry'] = _box(b'mp4a', struct.pack('>6xH8xHH4xI', 1, a['channels'], 16, a['scale'] << 16 & 0xFFFFFFFF), _full(b'esds', 0, 0, es))
            a['durations'], a['skip'] = [1024] * len(a['sizes']), 0
            tracks.append(a)
        if not tracks:
            raise Unsupported('the stream is empty')
        zero = min(t['first'] for t in tracks)
        for t in tracks:
            t['delay'] = (t['first'] - zero) / 90000
        _finish(f, mdat, tracks)
    return target


# ---- MP4 in ----

def _boxes(f, start, end):
    while start + 8 <= end:
        f.seek(start)
        size, kind = struct.unpack('>I4s', f.read(8))
        head = 8
        if size == 1:
            size, head = struct.unpack('>Q', f.read(8))[0], 16
        elif size == 0:
            size = end - start
        if size < head:
            raise Unsupported('damaged MP4')
        yield kind, start + head, start + size
        start += size


def _tree(f, start, end, *path):
    for kind, s, e in _boxes(f, start, end):
        if kind == path[0]:
            if len(path) == 1:
                yield s, e
            else:
                yield from _tree(f, s, e, *path[1:])


def _data(f, start, end, *path):
    for s, e in _tree(f, start, end, *path):
        f.seek(s)
        return f.read(e - s)
    return None


def _table(b, form, at=4):
    n = struct.unpack_from('>I', b, at)[0]
    return list(struct.iter_unpack(form, b[at + 4:at + 4 + n * struct.calcsize(form)]))


def _times(b):  # mvhd and mdhd: the timescale
    return struct.unpack_from('>I', b, 20 if b[0] else 12)[0]


def _read(path, want):
    """The first track of the wanted kind ('v' or 'a') with its samples, chunk by chunk."""
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        top = list(_boxes(f, 0, size))
        moov = next(((s, e) for k, s, e in top if k == b'moov'), None)
        if not moov:
            raise Unsupported('no moov')
        movie = _times(_data(f, *moov, b'mvhd'))
        for trak in _tree(f, *moov, b'trak'):
            hdlr = _data(f, *trak, b'mdia', b'hdlr')
            if hdlr[8:12] == {'v': b'vide', 'a': b'soun'}[want]:
                break
        else:
            return None
        tkhd = _data(f, *trak, b'tkhd')
        wide = 12 if tkhd[0] else 0
        number = struct.unpack_from('>I', tkhd, 20 if tkhd[0] else 12)[0]
        stbl = (*next(_tree(f, *trak, b'mdia', b'minf', b'stbl')),)
        stsd = _data(f, *stbl, b'stsd')
        t = {'kind': want, 'scale': _times(_data(f, *trak, b'mdia', b'mdhd')), 'matrix': tkhd[40 + wide:76 + wide],
             'wh': struct.unpack_from('>II', tkhd, 76 + wide), 'entry': stsd[8:8 + struct.unpack_from('>I', stsd, 8)[0]],
             'durations': [], 'shifts': [], 'sizes': [], 'sync': [], 'runs': [], 'delay': 0, 'skip': 0}
        elst = _data(f, *trak, b'edts', b'elst')
        if elst:
            for length, media, _ in _table(elst, '>QqI' if elst[0] else '>IiI'):
                if media < 0:
                    t['delay'] += length / movie
                else:
                    t['skip'] = media
                    break
        # plain sample tables
        stsz = _data(f, *stbl, b'stsz')
        fixed, n = struct.unpack_from('>II', stsz, 4) if stsz else (0, 0)
        if n:
            t['sizes'] = [fixed] * n if fixed else list(struct.unpack_from(f'>{n}I', stsz, 12))
            for k, v in _table(_data(f, *stbl, b'stts'), '>II'):
                t['durations'] += [v] * k
            ctts = _data(f, *stbl, b'ctts')
            for k, v in _table(ctts, '>Ii') if ctts else ():
                t['shifts'] += [v] * k
            t['shifts'] += [0] * (n - len(t['shifts']))
            stss = _data(f, *stbl, b'stss')
            keys = {x for x, in _table(stss, '>I')} if stss else None
            t['sync'] = [keys is None or i + 1 in keys for i in range(n)]
            stco = _data(f, *stbl, b'stco')
            where = [x for x, in (_table(stco, '>I') if stco else _table(_data(f, *stbl, b'co64'), '>Q'))]
            stsc = _table(_data(f, *stbl, b'stsc'), '>III')
            i = 0
            for c, (first, per, _) in enumerate(stsc):
                last = stsc[c + 1][0] - 1 if c + 1 < len(stsc) else len(where)
                for k in range(first - 1, last):
                    t['runs'].append((where[k], i, min(per, n - i)))
                    i += per
        # fragments
        trex = (0, 0, 0)
        for s, e in _tree(f, *moov, b'mvex', b'trex'):
            f.seek(s)
            x = struct.unpack('>6I', f.read(24))
            if x[1] == number:
                trex = x[3:]
        lead = None
        for kind, ms, me in top:
            if kind != b'moof':
                continue
            for s, e in _tree(f, ms, me, b'traf'):
                tfhd = _data(f, s, e, b'tfhd')
                flags, who = struct.unpack_from('>II', tfhd)
                if who != number:
                    continue
                at, base, (dur, size_, fl) = 8, ms - 8, trex
                if flags & 1:
                    base, at = struct.unpack_from('>Q', tfhd, at)[0], at + 8
                at += 4 if flags & 2 else 0
                if flags & 8:
                    dur, at = struct.unpack_from('>I', tfhd, at)[0], at + 4
                if flags & 0x10:
                    size_, at = struct.unpack_from('>I', tfhd, at)[0], at + 4
                if flags & 0x20:
                    fl = struct.unpack_from('>I', tfhd, at)[0]
                tfdt = _data(f, s, e, b'tfdt')
                if tfdt:
                    now = struct.unpack_from('>Q' if tfdt[0] else '>I', tfdt, 4)[0]
                    if lead is None:
                        lead = now
                    elif t['durations']:  # keep gaps between fragments
                        gap = now - lead - t['clock']
                        if gap > 0:
                            t['durations'][-1] += gap
                    t['clock'] = now - lead
                pos = base
                for rs, re_ in _tree(f, s, e, b'trun'):
                    f.seek(rs)
                    r = f.read(re_ - rs)
                    rf, count = struct.unpack_from('>II', r)
                    q = 8
                    if rf & 1:
                        pos, q = base + struct.unpack_from('>i', r, q)[0], q + 4
                    first = None
                    if rf & 4:
                        first, q = struct.unpack_from('>I', r, q)[0], q + 4
                    names = [k for k in (0x100, 0x200, 0x400, 0x800) if rf & k]
                    rows = struct.iter_unpack('>' + ''.join('i' if k == 0x800 else 'I' for k in names), r[q:q + 4 * len(names) * count]) if names else ((),) * count
                    begin, total = len(t['sizes']), 0
                    for i, row in enumerate(rows):
                        row = dict(zip(names, row))
                        z, g = row.get(0x200, size_), row.get(0x400, first if i == 0 and first is not None else fl)
                        t['sizes'].append(z)
                        t['durations'].append(row.get(0x100, dur))
                        t['shifts'].append(row.get(0x800, 0))
                        t['sync'].append(not g & 0x10000)
                        total += z
                    t['clock'] = t.get('clock', 0) + sum(t['durations'][begin:])
                    t['runs'].append((pos, begin, len(t['sizes']) - begin))
                    pos += total
    if not t['sizes']:
        raise Unsupported('no samples')
    first = clock = None  # the picture starts at its earliest frame; a later start becomes a wait
    for d, x in zip(t['durations'][:64], t['shifts']):
        clock = clock or 0
        first = clock + x if first is None else min(first, clock + x)
        clock += d
    if first > t['skip']:
        t['delay'] += (first - t['skip']) / t['scale']
        t['skip'] = first
    t['keys'] = None if all(t['sync']) else [i + 1 for i, k in enumerate(t['sync']) if k]
    return t


def join(video, audio, target):
    """audio may be None: then the file is only rewritten as a plain MP4. video may be None: sound only."""
    sources = []
    if video:
        sources.append((video, _read(video, 'v')))
        if not audio:
            sources.append((video, _read(video, 'a')))
    if audio:
        sources.append((audio, _read(audio, 'a')))
    sources = [(p, t) for p, t in sources if t]
    if not sources:
        raise Unsupported('nothing to join')
    order = []
    for k, (_, t) in enumerate(sources):
        clock = 0
        for pos, i, n in t['runs']:  # chunks of at most about half a second
            while n > 0:
                m, span = 0, 0
                while m < n and span < t['scale'] // 2:
                    span += t['durations'][i + m]
                    m += 1
                size = sum(t['sizes'][i:i + m])
                order.append((clock / t['scale'] + t['delay'], k, pos, size, m))
                clock, pos, i, n = clock + span, pos + size, i + m, n - m
        t['offsets'], t['chunks'] = [], []
    order.sort(key=lambda x: x[:2])
    files = [open(p, 'rb') for p, _ in sources]
    try:
        with open(target, 'wb') as out:
            mdat = _start(out)
            for _, k, pos, size, m in order:
                t = sources[k][1]
                t['offsets'].append(out.tell())
                t['chunks'].append(m)
                files[k].seek(pos)
                data = files[k].read(size)
                if len(data) != size:
                    raise Unsupported('the file is cut short')
                out.write(data)
            _finish(out, mdat, [t for _, t in sources])
    finally:
        for f in files:
            f.close()
    return target
