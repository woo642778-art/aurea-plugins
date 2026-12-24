#!/usr/bin/env python3
"""check_ipa.py base.ipa new.ipa engine.patched [AmApp]   compares both and looks at everything that was added."""
import io
import json
import plistlib
import re
import sys
import zipfile

from PIL import Image

R = 'Payload/AbsentMotion.app/'
E = R + 'assets/effects/'
a, b = zipfile.ZipFile(sys.argv[1]), zipfile.ZipFile(sys.argv[2])
na, nb = a.namelist(), b.namelist()
assert len(nb) == len(set(nb)) == len({x.lower() for x in nb}), 'a name stands twice'
assert set(na) <= set(nb), 'a file of the app is missing'
changed = [f for f in na if a.getinfo(f).CRC != b.getinfo(f).CRC]
print('changed files:', [f[len(R):] for f in changed if 'i18n' not in f], '+', sum('i18n' in f for f in changed), 'translations')
assert all(a.getinfo(f).external_attr == b.getinfo(f).external_attr for f in na)
assert b.testzip() is None
old, new = json.loads(a.read(E + 'index.json')), json.loads(b.read(E + 'index.json'))
assert new[:len(old)] == old and len(new) == len(set(new))
have, bad = set(nb), 0
for k in new[len(old):]:
    d = json.loads(b.read(f'{E}{k}.json'))
    assert d['id'] == k and d['name'].strip() and d['sksl'], k
    im = Image.open(io.BytesIO(b.read(f'{E}thumb/{k}.webp')))
    assert im.width == im.height >= 128, k
    p = re.sub('[^a-z0-9]', '', d['name'].lower())
    if f'{R}assets/help/effects/{p}.html' not in have:
        bad += 1
        print('no help page', k, repr(d['name']))
for f, x in zip(('AmEngine', 'AmApp'), sys.argv[3:]):
    assert b.read(f'{R}Frameworks/{f}.framework/{f}') == open(x, 'rb').read(), f
for f in changed:
    f = f[len(R):]
    assert f in ('Info.plist', 'assets/licenses.txt', 'assets/effects/index.json', 'assets/true-plugins/bundled/index.json') \
        or f.startswith(('assets/effects/i18n/', 'Frameworks/')) or re.fullmatch(r'assets/effects/\w+\.json', f), f
for f in set(nb) - set(na):
    assert re.match(r'assets/(effects/([\w.-]+\.json|thumb/)|help/effects/|true-plugins/bundled/)', f[len(R):]), f
if 'Info.plist' in ''.join(changed):
    p, q = (plistlib.loads(z.read(R + 'Info.plist')) for z in (a, b))
    print('Info.plist:', {k: (p.get(k), q.get(k)) for k in p.keys() | q.keys() if p.get(k) != q.get(k)})
P = R + 'assets/true-plugins/bundled/'
if P + 'index.json' in have:
    plug = json.loads(b.read(P + 'index.json'))
    assert {P + x for x in plug} == {f for f in nb if f.startswith(P) and f.endswith('.tmplugin')}
    for x in plug:
        z = zipfile.ZipFile(io.BytesIO(b.read(P + x)))
        m = json.loads(z.read('plugin.json'))
        assert z.testzip() is None and m['id'] + '.tmplugin' == x and m['entry'] in z.namelist(), x
    print('plugins:', len(plug), plug[-1])
binaries = {f for f in changed if b.read(f)[:4] == b'\xcf\xfa\xed\xfe'}
assert binaries == {f'{R}Frameworks/{f}.framework/{f}' for f in ('AmEngine', 'AmApp')[:len(sys.argv) - 3]}, binaries
print(len(old), '->', len(new), 'effects, files', len(na), '->', len(nb), ', effects without a help page', bad)
