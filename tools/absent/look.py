#!/usr/bin/env python3
"""Looks through the renders: effects that draw nothing or leave the picture as it is, and effects of two sources that have the same name and the same look.

  look.py --info ab/info.json --effects ab/all --renders ab/renders --plain ab/plain.webp --out duplicates.json
"""
import argparse
import collections
import json
import re

import numpy as np
from PIL import Image

RANK = {'maki': 0, 'ours': 1, 'tm': 2}          # the one that stays; effects of ours always stay


def main():
    a = argparse.ArgumentParser()
    for x in ('info', 'effects', 'renders', 'plain', 'out'):
        a.add_argument('--' + x, required=True)
    o = a.parse_args()
    info = json.load(open(o.info))
    read = lambda f: np.asarray(Image.open(f).convert('RGB').resize((128, 128), Image.BOX)).astype(np.float32) / 255  # noqa: E731
    plain, blank, same, missing = read(o.plain), [], [], []
    by, pic = collections.defaultdict(list), {}
    for k, i in info.items():
        try:
            p = pic[k] = read(f'{o.renders}/{k}.webp')
        except FileNotFoundError:
            missing.append(k)
            continue
        if np.abs(p - p.mean((0, 1))).max() < .02:
            blank.append(k)
        elif np.abs(p - plain).mean() < .003:
            same.append(k)
        by[re.sub('[^a-z0-9]', '', i['name'].lower())].append(k)
    drop, near = [], []
    count = lambda k: len(json.load(open(f'{o.effects}/{k}.json'))['params'])  # noqa: E731
    for name, ks in by.items():
        ks.sort(key=lambda k: RANK[info[k]['from']])
        keep = []
        for k in ks:
            d = min(((float(np.abs(pic[k] - pic[q]).mean()), q) for q in keep), default=(1, ''))
            if d[0] < .006 and info[k]['from'] != 'ours' and k not in same and k not in blank and count(k) <= count(d[1]):
                drop.append(k)
                near.append((round(d[0], 4), k, d[1]))
            else:
                keep.append(k)
    json.dump(sorted(drop), open(o.out, 'w'), indent=0)
    c = lambda x: dict(collections.Counter(info[k]['from'] for k in x))  # noqa: E731
    print('missing', c(missing), 'one colour', c(blank), 'unchanged', c(same), 'repeated', c(drop))
    json.dump({'blank': blank, 'same': same, 'near': near, 'missing': missing}, open(o.out + '.report', 'w'))


if __name__ == '__main__':
    main()
