#!/usr/bin/env python3
"""check_ipa.py base.ipa new.ipa engine.patched [AmApp]   compares both and looks at everything that was added."""
import io
import json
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
binaries = {f for f in changed if b.read(f)[:4] == b'\xcf\xfa\xed\xfe'}
assert binaries == {f'{R}Frameworks/{f}.framework/{f}' for f in ('AmEngine', 'AmApp')[:len(sys.argv) - 3]}, binaries
print(len(old), '->', len(new), 'effects, files', len(na), '->', len(nb), ', effects without a help page', bad)
