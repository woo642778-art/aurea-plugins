#!/usr/bin/env python3
"""Puts the collected effects into the official AbsentMotion IPA, or into True Motion's. Every other file is copied byte for byte.

  build_ipa.py --base AbsentMotion-5.7.1-ios.ipa --effects ab/all --info ab/info.json --renders ab/renders --maki MakiMotion.app/assets \
               --packs maki_online.json --engine AmEngine.patched --out AbsentMotion-5.7.1-plus.ipa

For True Motion add: --product "True Motion v2.9.4 (GPL-3.0)" --newer <folder with effect files of AbsentMotion 5.7.1> --plugin tm_plugin --title "True Motion+"
"""
import argparse
import collections
import html
import io
import json
import os
import plistlib
import re
import struct
import zipfile

from PIL import Image

ROOT = 'Payload/AbsentMotion.app/'
ENGINE = ROOT + 'Frameworks/AmEngine.framework/AmEngine'
APP = ROOT + 'Frameworks/AmApp.framework/AmApp'
STAMP = (2026, 12, 24, 0, 0, 0)
SOURCE = {'maki': 'Maki Motion', 'tm': 'True Motion', 'ours': 'AUREA Plugins'}
KIND = {'float': 'Number', 'angle': 'Angle', 'choice': 'Choice', 'switch': 'Switch', 'color': 'Colour', 'point': 'Point', 'text': 'Text'}
NOTE = '''


================================================================================
Effects added to this build (not part of the official release)
================================================================================
This is a changed copy of {product}. It is not made or supported by that project.
Changed: assets/effects, assets/help/effects, this file, and Frameworks/AmEngine (built-in effects may have passes; effects compile when they are first used).
The tools that made the changes: github.com/woo642778-art/aurea-plugins, tools/absent.
{more}
'''

APP_NOTE = '''
================================================================================
Tools added to this build
================================================================================
Frameworks/AmApp was built again from the public AbsentMotion 5.7.1 source with tools/absent/app/plus.patch from
github.com/woo642778-art/aurea-plugins. The added tools are newly written; no code of Maki Motion, True Motion, AUREA or NodeMotion is in them.
'''


def page(name):
    return re.sub('[^a-z0-9]', '', name.lower())


def shown(p, v):
    if p['type'] == 'switch':
        return 'On' if v else 'Off'
    if p['type'] == 'choice':
        o = p.get('options', [])
        return str(o[int(v)]) if 0 <= int(v) < len(o) else str(v)
    if p['type'] == 'point':
        return ', '.join(f'{x:g}' for x in v)
    if isinstance(v, (int, float)):
        return f'{v * 100:g}%' if p.get('percent') else f'{v:g}'
    return str(v)


def section(d, i, level):
    e, rows = html.escape, []
    for p in d['params']:
        r = f'{shown(p, p["min"])} to {shown(p, p["max"])}' if p['type'] in ('float', 'angle') and 'min' in p and 'max' in p else ', '.join(map(str, p.get('options', [])))
        rows.append(f'<tr><td data-label="Setting"><strong>{e(p.get("label", p["id"]))}</strong></td><td data-label="Type">{KIND.get(p["type"], p["type"])}</td>'
                    f'<td data-label="Range">{e(r)}</td><td data-label="Default">{e(shown(p, p.get("default", "")))}</td></tr>')
    t = '' if not rows else (f'<h{level + 1}>Settings</h{level + 1}><div class="table-wrap"><table class="params"><thead><tr><th>Setting</th><th>Type</th><th>Range</th><th>Default</th></tr></thead>'
                             '<tbody>' + ''.join(rows) + '</tbody></table></div>')
    return (f'<h{level}>{e(d["name"])}</h{level}><p class="meta">{e(i["credit"])}</p><img class="fx-thumb" src="../../effects/thumb/{d["id"]}.webp" width="192" height="192" alt="">'
            f'<p>{e(d.get("description", ""))}</p>{t}')


def help_page(items):
    e, name = html.escape, items[0][0]['name']
    body = section(*items[0], 1) + ''.join(section(d, i, 2) for d, i in items[1:])
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(name)} effect | AbsentMotion</title><meta name="color-scheme" content="light dark"><link rel="stylesheet" href="../assets/site.css"></head>'
            '<body class="app" data-page="effect"><header class="top appbar"><nav class="main" aria-label="Help"><a href="../index.html">Contents</a><a href="../effects/index.html">Effects</a></nav></header>'
            f'<div class="wrap"><main id="main">{body}</main></div></body></html>\n').encode()


def small(path, size=256):
    im = Image.open(path)
    if im.width == size and path.endswith('.webp'):
        return open(path, 'rb').read()
    b = io.BytesIO()
    im.convert('RGB').resize((size, size), Image.LANCZOS).save(b, 'WEBP', quality=82, method=4)
    return b.getvalue()


def copy_raw(zin, i, zout):
    """Moves an entry without unpacking it."""
    f = zin.fp
    f.seek(i.header_offset)
    h = f.read(30)
    n, x = struct.unpack('<HH', h[26:30])
    f.seek(i.header_offset + 30 + n + x)
    j = zipfile.ZipInfo(i.filename, i.date_time)
    for k in ('compress_type', 'create_system', 'create_version', 'extract_version', 'external_attr', 'internal_attr', 'CRC', 'compress_size', 'file_size'):
        setattr(j, k, getattr(i, k))
    j.flag_bits = i.flag_bits & ~8
    j.header_offset = zout.fp.tell()
    zout.fp.write(j.FileHeader(False))
    left = i.compress_size
    while left:
        b = f.read(min(left, 1 << 20))
        zout.fp.write(b)
        left -= len(b)
    zout.filelist.append(j)
    zout.NameToInfo[j.filename] = j
    zout.start_dir = zout.fp.tell()
    zout._didModify = True


def main():
    a = argparse.ArgumentParser()
    for x in ('base', 'effects', 'info', 'renders', 'maki', 'packs', 'engine', 'out'):
        a.add_argument('--' + x, required=True)
    a.add_argument('--app', help='AmApp built by .github/workflows/absent-ios.yml')
    a.add_argument('--product', default='AbsentMotion 5.7.1 (Apache License 2.0)')
    a.add_argument('--newer', help='folder with index.json and newer files of effects the app already has')
    a.add_argument('--plugin', help='folder of a True Motion plugin that is added to the bundled ones')
    a.add_argument('--title', help='name under the app icon')
    o = a.parse_args()
    info, keys = json.load(open(o.info)), json.load(open(o.effects + '/index.json'))
    licence = {}
    for f in o.packs.split(','):
        for d in json.load(open(f)):
            licence[d['_src'], d['id']] = (d.get('author', ''), d.get('licence', ''))
    base = zipfile.ZipFile(o.base)
    names = set(base.namelist())
    E, new = ROOT + 'assets/effects/', {}
    old = json.loads(base.read(E + 'index.json'))
    pages, credits = collections.defaultdict(list), collections.defaultdict(list)
    for k in keys:
        d, i = json.load(open(f'{o.effects}/{k}.json')), dict(info[k])
        who, lic = licence.get((i.get('src'), i['slug']), ('', ''))
        if i['from'] == 'tm':
            lic = 'GPL-3.0, https://github.com/Mushroom65/TrueMotion, converted to this format'
        i['credit'] = f'Added from {SOURCE[i["from"]]}' + (f', by {who}' if who else '')
        credits[SOURCE[i['from']], who, lic].append(d['name'])
        new[E + k + '.json'] = open(f'{o.effects}/{k}.json', 'rb').read()
        pack = 'maki-classics' if i.get('src', '').startswith('maki') else i.get('src')
        if i['from'] == 'maki' and pack == 'core':
            for t in os.listdir(o.maki + '/effects/thumb'):
                if t.startswith(k + '.'):
                    new[E + 'thumb/' + t] = open(f'{o.maki}/effects/thumb/{t}', 'rb').read()
        elif i['from'] == 'maki':
            new[E + f'thumb/{k}.webp'] = small(f'{o.maki}/effects/packs/{pack}.{i["slug"]}.webp')
        else:
            new[E + f'thumb/{k}.webp'] = small(f'{o.renders}/{k}.webp')
        assert E + f'thumb/{k}.webp' in new, k
        pages[page(d['name'])].append((d, i))
    for p, items in pages.items():
        f = ROOT + f'assets/help/effects/{p}.html'
        if f not in names:
            new[f] = help_page(items)
    clash = [f for f in new if f in names]
    if clash:
        raise SystemExit(f'would replace files of the app: {clash[:5]}')
    # from here on files that exist and grow
    more = []
    if o.newer:
        fresh = json.load(open(o.newer + '/index.json'))
        assert set(fresh) <= set(old)
        for k in fresh:
            new[E + k + '.json'] = open(f'{o.newer}/{k}.json', 'rb').read()
        more.append('Brought up to AbsentMotion 5.7.1 (Apache License 2.0): ' + ', '.join(fresh) + '.\n')
    if o.plugin:
        q, at = json.load(open(o.plugin + '/plugin.json'))['id'], ROOT + 'assets/true-plugins/bundled/'
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in ('plugin.json', 'main.js', 'NOTICE.txt'):
                z.writestr(zipfile.ZipInfo(f, STAMP), open(f'{o.plugin}/{f}', 'rb').read(), zipfile.ZIP_DEFLATED)
        assert at + q + '.tmplugin' not in names
        new[at + q + '.tmplugin'] = buf.getvalue()
        new[at + 'index.json'] = json.dumps(json.loads(base.read(at + 'index.json')) + [q + '.tmplugin'], indent=2).encode()
        more.append('Added plugin: ' + q + ' (MIT License).\n')
    if o.title:
        t = plistlib.loads(base.read(ROOT + 'Info.plist'))
        t['CFBundleDisplayName'] = o.title
        new[ROOT + 'Info.plist'] = plistlib.dumps(t, fmt=plistlib.FMT_BINARY, sort_keys=False)
    new[E + 'index.json'] = json.dumps(old + keys, indent=1).encode()
    core = [k for k in keys if info[k].get('src') == 'core']
    for f in sorted(names):
        m = re.fullmatch(re.escape(E) + r'i18n/([\w-]+)\.json', f)
        if m:
            t, s = json.loads(base.read(f)), json.load(open(f'{o.maki}/effects/i18n/{m[1]}.json'))
            t['effects'].update({k: s['effects'][k] for k in core if k in s['effects']})
            new[f] = json.dumps(t, ensure_ascii=False, separators=(',', ':')).encode()
    note = NOTE.replace('{product}', o.product).replace('{more}', ''.join(more)) + '\n'.join(f'{s}{": " + w if w else ""}{" [" + c + "]" if c else ""}: {len(n)} effects\n  ' + ', '.join(sorted(n, key=str.lower)) + '\n'
                            for (s, w, c), n in sorted(credits.items()))
    gpl = '\n' + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'GPL-3.0.txt')).read()
    new[ROOT + 'assets/licenses.txt'] = base.read(ROOT + 'assets/licenses.txt') + (note + gpl).encode()
    new[ENGINE] = open(o.engine, 'rb').read()
    assert len(new[ENGINE]) == base.getinfo(ENGINE).file_size
    if o.app:
        new[APP] = open(o.app, 'rb').read()
        assert new[APP][:4] == b'\xcf\xfa\xed\xfe'
        new[ROOT + 'assets/licenses.txt'] += APP_NOTE.encode()
    with zipfile.ZipFile(o.out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for i in base.infolist():
            if i.filename not in new:
                copy_raw(base, i, z)
        z.fp.seek(z.start_dir)
        for f, b in new.items():
            was = base.getinfo(f) if f in names else None
            j = zipfile.ZipInfo(f, STAMP)
            j.create_system, j.external_attr = 3, was.external_attr if was else 0o100644 << 16
            j.compress_type = zipfile.ZIP_STORED if f.endswith(('.webp', '.avif', '.png')) else zipfile.ZIP_DEFLATED
            z.writestr(j, b)
    print(len(old), '+', len(keys), 'effects,', len(new), 'files written,', os.path.getsize(o.out), 'bytes')


if __name__ == '__main__':
    main()
