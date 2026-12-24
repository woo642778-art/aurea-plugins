#!/usr/bin/env python3
"""Makes the converted effects light enough to be built into AbsentMotion.

Nearly every plugin carries the same finishing block (grain, vignette, colour grade, glow, alpha, pulse ...). AbsentMotion has effects of its own
for those, and thousands of copies cost the engine about 900 MB. This script fixes the settings of the shared block at their defaults, lets slim.py
remove the code behind them, and keeps every setting that belongs to the effect itself. The picture at the defaults does not change.

  lighten.py --effects mk/effects --out ab/ours --shard 0/4 [--before older/effects]

Overall7 moved the settings of the effects themselves into sections too, so counting names no longer tells them from the shared block. With --before,
an older conversion decides: what was shared there is fixed, what it did not have is fixed only when it is a switch that shows a section.
"""
import argparse
import collections
import glob
import json
import os
import re

import slim as Z

COMMON = 40            # a setting inside a section counts as shared when this many plugins have it
CATEGORY = {'stylize': 'drawing', 'noise': 'procedural', 'beat': 'move'}


def label(text):
    text = re.sub(r'^(finish|ext|extension|extensions|texture|glow|blend|grade|detail|color|colour|alpha|matte|animation)s?\s*[:-]\s*', '', text.lower())
    return re.sub(r'\s*\([^)]*\)', '', text).strip()


def shared(files):
    seen = collections.defaultdict(set)
    for f in files:
        for p in json.load(open(f))['params']:
            if p.get('section'):
                seen[label(p['label'])].add(f)
    return {k for k, v in seen.items() if len(v) >= COMMON}


UNI = re.compile(r'uniform (\w+) ([^;]+);')


def stages(d):
    return [d] + [p for p in d.get('passes', []) if p.get('sksl')]


def run(d, frozen):
    out, alive = [], set()
    for s in stages(d):
        t = Z.slim(s['sksl'], {k: v for k, v in frozen.items() if re.search(r'\b%s\b' % re.escape(k), s['sksl'])})
        out.append(t)
        for m in UNI.finditer(t):
            alive |= {n.split('[')[0] for n in m[2].split(',')}
    return out, alive


def common_prefix(a, b):
    n = 0
    while n < min(len(a), len(b)) and a[n].lower() == b[n].lower():
        n += 1
    return n


def candidates(d, common):
    return {p['id'] for p in d['params'] if p.get('section') and p['type'] != 'text'
            and (label(p['label']) in common or p.get('header') or 'show' in p['label'].lower() and p['type'] == 'switch')}


def lighten(d, common, before=None):
    pick = candidates(d, common)
    if before:
        had = {p['id'] for p in before['params']}
        pick = candidates(before, common) | {p['id'] for p in d['params'] if p['type'] == 'switch' and 'show' in p['label'].lower() and p['id'] not in had}
    fixed = {n for p in d.get('passes', []) for n in [(p.get('when') or {}).get('param'), p.get('blur')] if isinstance(n, str)}
    fixed |= {d.get('repeat'), (d.get('when') or {}).get('param')}
    frozen = {p['id']: (p, p['default']) for p in d['params'] if p['id'] in pick and p['id'] not in fixed}
    _, before = run(d, {})
    texts, alive = run(d, frozen)
    kept = [p['id'] for p in d['params'] if p['id'] not in frozen]
    dead = [k for k in kept if k in before and k not in alive]
    back = set()
    for k in dead:
        for f in frozen:
            if f in before and common_prefix(f, k) >= max(3, .6 * min(len(k), len(f))):
                back.add(f)
    if back:
        frozen = {k: v for k, v in frozen.items() if k not in back}
        texts, alive = run(d, frozen)
    params, ids = [], set()
    for p in d['params']:
        if p['id'] in frozen or p['id'] not in alive and p['id'] not in fixed and p['type'] != 'text':
            continue
        p = dict(p)
        p.pop('header', None)
        w = {k: v for k, v in (p.pop('when', None) or {}).items() if k in ids}
        if w:
            p['when'] = w
        ids.add(p['id'])
        params.append(p)
    r = dict(d, params=params, category=CATEGORY.get(d['category'], d['category']))
    r['passes'] = [dict(p) for p in d.get('passes', [])]
    for s, t in zip(stages(r), texts):
        s['sksl'] = t
    if not r['passes']:
        r.pop('passes')
    start = {p['id']: p['default'] for p in params}
    pre, seen = [], [{}]
    for q in d.get('presets', []):
        v = {k: x for k, x in q['params'].items() if k in ids and x != start[k]}
        if v not in seen:
            seen.append(v)
            pre.append(dict(q, params=v))
    r['presets'] = pre
    if not pre:
        r.pop('presets')
    return r, {'params': [len(d['params']), len(params)], 'dead': [k for k in dead if k not in alive],
               'bytes': [sum(len(s['sksl']) for s in stages(d)), sum(map(len, texts))], 'presets': [len(d.get('presets', [])), len(pre)]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--effects', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--shard', default='0/1')
    a.add_argument('--only')
    a.add_argument('--before', help='effects folder of an older conversion')
    o = a.parse_args()
    files = sorted(glob.glob(o.effects + '/*/*.json'))
    common = shared(sorted(glob.glob(o.before + '/*/*.json')) if o.before else files)
    i, n = map(int, o.shard.split('/'))
    os.makedirs(o.out, exist_ok=True)
    log = []
    for f in files[i::n]:
        pack = os.path.basename(os.path.dirname(f))
        d = json.load(open(f))
        key = f'{pack}-{d["id"]}'
        if o.only and not re.search(o.only, key):
            continue
        try:
            old = f'{o.before}/{pack}/{os.path.basename(f)}'
            r, s = lighten(d, common, json.load(open(old)) if o.before and os.path.exists(old) else None)
            r['id'] = key
            json.dump(r, open(f'{o.out}/{key}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
            log.append(dict(s, key=key))
        except Exception as e:
            log.append({'key': key, 'error': f'{type(e).__name__}: {e}'})
    json.dump(log, open(f'{o.out}/../light{i}.json', 'w'))
    ok = [x for x in log if 'error' not in x]
    print(len(log), 'errors', len(log) - len(ok), *[(k, *(round(sum(x[k][j] for x in ok) / max(len(ok), 1), 1) for j in (0, 1))) for k in ('params', 'bytes', 'presets')],
          'dead', sum(len(x['dead']) for x in ok))


if __name__ == '__main__':
    main()
