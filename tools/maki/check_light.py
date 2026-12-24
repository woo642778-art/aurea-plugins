#!/usr/bin/env python3
"""Draws every effect before and after lighten.py with the same settings and compares the pixels.

  check_light.py --effects mk/effects --light ab/ours --out ab/check --shard 0/4 [--vary 7]
"""
import argparse
import base64
import glob
import json
import os
import random
import re
import sys

import numpy as np
import skia

import compare as C

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'absent'))
import es2  # noqa: E402


BACK = C.SK_SRC


def number(p, v):
    k = p['type']
    if k == 'point':
        return [float(x) for x in v]
    if k == 'color':
        h = v.lstrip('#')
        a, h = (h[:2], h[2:]) if len(h) == 8 else ('ff', h)
        return [int(x, 16) / 255 for x in (h[:2], h[2:4], h[4:], a)]
    return [float(v)]


def vary(params, seed):
    r, out = random.Random(seed), {}
    for p in params:
        k, v = p['type'], p['default']
        if r.random() < .5:
            continue
        if k == 'choice':
            v = r.randrange(len(p['options']))
        elif k == 'switch':
            v = r.random() < .5
        elif k in ('float', 'angle') and 'min' in p and 'max' in p:
            lo, hi = p['min'], p['max']
            v = v + (r.uniform(lo, hi) - v) * r.uniform(0, .5)
            if p.get('step', .01) >= 1:
                v = round(v)
        elif k == 'color':
            v = '#%06x' % r.randrange(1 << 24)
        out[p['id']] = number(p, v)
    return out


def tight(src):
    """compare.py reads uniform lines without spaces only. This Skia draws nothing for `#version 300`."""
    if '#version' in src:
        src = es2.rewrite(src)
    return re.sub(r'(uniform \w+ )([^;]+);', lambda m: m[1] + re.sub(r'\s+', '', m[2]) + ';', src)


def draw(d, vals):
    targets = {'backdrop': (BACK, 1)}
    for k, b in d.get('images', {}).items():
        im = skia.Image.MakeFromEncoded(base64.b64decode(b))
        targets[k] = (im, 1 / im.width())
    v = {p['id']: number(p, p['default']) for p in d['params'] if p['type'] != 'text'}
    v.update({k: x for k, x in vals.items() if k in v})
    for p in d.get('passes', []):
        n = p.get('downsample', 1)
        targets[p['target']] = (C.run_sksl(tight(p['sksl']), v, targets, n, False), n)
    return np.nan_to_num(np.clip(C.premul(C.run_sksl(tight(d['sksl']), v, targets, 1, True)), 0, 1))


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--effects', required=True)
    a.add_argument('--light', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--shard', default='0/1')
    a.add_argument('--vary', type=int)
    o = a.parse_args()
    i, n = map(int, o.shard.split('/'))
    os.makedirs(o.out, exist_ok=True)
    rows = []
    for j, f in enumerate(sorted(glob.glob(o.effects + '/*/*.json'))[i::n]):
        d = json.load(open(f))
        key = os.path.basename(os.path.dirname(f)) + '-' + d['id']
        row = {'key': key}
        try:
            e = json.load(open(f'{o.light}/{key}.json'))
            vals = vary(e['params'], f'{o.vary}{key}') if o.vary else {}
            x, y = draw(d, vals), draw(e, vals)
            row['mae'], row['max'] = float(np.abs(x - y).mean()), float(np.abs(x - y).max())
        except Exception as ex:  # noqa: BLE001
            row['error'] = f'{type(ex).__name__}: {ex}'[:200]
        rows.append(row)
        if j % 50 == 0:
            json.dump(rows, open(f'{o.out}/{"v" if o.vary else "d"}{i}.json', 'w'))
    json.dump(rows, open(f'{o.out}/{"v" if o.vary else "d"}{i}.json', 'w'))


if __name__ == '__main__':
    main()
