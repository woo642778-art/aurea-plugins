#!/usr/bin/env python3
"""Puts every effect that goes into the app in one folder: Maki Motion's, True Motion's and ours, with keys that do not clash.

  collect.py --maki maki_missing.json,maki_online.json --tm ab/tm --ours ab/ours --absent AbsentMotion/assets/effects --out ab/all
"""
import argparse
import glob
import json
import os
import re

import es2

HERE = os.path.dirname(os.path.abspath(__file__))
PACK = {'maki-classics': 'Maki Classics', 'nova-151': 'Nova 151', 'compositor-fx': 'Compositor FX', 'toji-motion': 'Toji Motion',
        'ultra-motion': 'Ultra Motion', 'studio-fx': 'Studio FX', 'classic-fx': 'Classic FX'}

KNOWN = {'color', 'drawing', 'blur', 'distort', 'procedural', '3d', 'move', 'repeat', 'key', 'opacity', 'text', 'other'}
CATEGORY = {'stylize': 'drawing', 'noise': 'procedural', 'beat': 'move'}

# Two plugins ship with an opacity of 0, so the layer would vanish as soon as they are added.
DEFAULTS = {'digieffects-channel-noise': {'alphaAmt': 100}, 'borisfx-sapphire-warp-drops': {'alphaScale': 1}}

# One direction of a gaussian. A first small pair hides the steps between the samples of the second one.
LAZY = '/*lazy*/'          # engine/lazy.c compiles these when a layer first uses them
BLUR = '''uniform shader %(src)s;uniform float3x3 fromLayer;uniform float %(id)s;
half4 main(float2 c){float s=max(%(id)s,0.)*%(k).6f*.5*(length(fromLayer[0].xy)+length(fromLayer[1].xy));
if(s<.05)return %(src)s.eval(c);
float2 d=float2(%(dir)s)*s*.25;half4 r=half4(0.);float w=0.;
for(int i=-12;i<=12;i++){float x=float(i)*.25,g=exp(-.5*x*x);r+=%(src)s.eval(c+d*float(i))*half(g);w+=g;}
return r/half(w);}'''


def maki_blur(d):
    """AbsentMotion takes a number or a setting as the strength of a blur pass, Nova 151 has five effects with `setting*number`."""
    out = []
    for p in d.get('passes', []):
        m = re.fullmatch(r'(\w+)\*([\d.]+)', str(p.get('blur', '')))
        if not m:
            out.append(p)
            continue
        src, sigma = 'image', float(m[2]) / 3
        for i, (k, way) in enumerate(((.3, '1.,0.'), (.3, '0.,1.'), (.954, '1.,0.'), (.954, '0.,1.'))):
            t = p['target'] if i == 3 else f'{p["target"]}_{i}'
            q = {'target': t, 'downsample': 2, 'sksl': BLUR % {'src': src, 'id': m[1], 'k': sigma * k, 'dir': way}}
            out.append(dict(q, when=p['when']) if 'when' in p else q)
            src = t
    if out:
        d['passes'] = out
    return d


def main():
    a = argparse.ArgumentParser()
    for x in ('maki', 'tm', 'ours', 'absent', 'out'):
        a.add_argument('--' + x, required=True)
    a.add_argument('--ours-raw', help='the plugins before lighten.py, for the names in not_slimmed.json')
    o = a.parse_args()
    lists = json.load(open(HERE + '/exclude.json'))
    skip, app = set(lists['keys']), set(lists['true_motion'])
    plain = set(json.load(open(HERE + '/not_slimmed.json')))     # check_light.py saw a difference or could not draw them
    gpu = set(json.load(open(HERE + '/gpu_only.json')))          # integer functions and moving array indices, only for the GPU
    drop = set(json.load(open(HERE + '/duplicates.json'))) if os.path.exists(HERE + '/duplicates.json') else set()
    items = []
    for d in [x for f in o.maki.split(',') for x in json.load(open(f))]:
        src = d.pop('_src')
        if d.get('native'):
            continue
        slug, pack = d['id'], None
        if src != 'core':
            pack = 'maki-classics' if src.startswith('maki') else src
            d['id'] = f'{pack}-{slug}'
            d['aliases'] = [x for x in [d.pop('author', None), PACK[pack]] if x] + d.get('aliases', [])
        items.append((maki_blur(d), {'from': 'maki', 'src': src, 'slug': slug}))
    for f in sorted(glob.glob(o.tm + '/light/*.json')):
        d = json.load(open(f))
        if d['id'] in app:
            continue
        if d['id'] in plain:
            d = json.load(open(f'{o.tm}/raw/tm/{d["id"]}.json'))
        d.setdefault('aliases', []).append('True Motion')
        items.append((d, {'from': 'tm', 'slug': d['id']}))
    seen = set()
    for f in sorted(glob.glob(o.ours + '/*.json')):
        if o.ours_raw and os.path.basename(f)[:-5] in plain:
            f = f'{o.ours_raw}/{os.path.basename(f)}'
        d = json.load(open(f))
        if d['id'] in skip:
            seen.add(d['id'])
            continue
        for p in d['params']:
            p['default'] = DEFAULTS.get(d['id'], {}).get(p['id'], p['default'])
        items.append((d, {'from': 'ours', 'slug': d['id']}))
    if skip - seen:
        print('exclude.json names unknown effects:', sorted(skip - seen))
    have = set(json.load(open(o.absent + '/index.json')))
    os.makedirs(o.out, exist_ok=True)
    keys, info = [], {}
    for d, i in items:
        if d['id'] in drop:
            continue
        if d['id'] in have or d['id'] in info or not re.fullmatch(r'[a-z0-9][a-z0-9.-]*', d['id']):
            raise SystemExit('bad or repeated key ' + d['id'])
        if d['id'] not in gpu:
            for x in [d] + d.get('passes', []):
                if '#version' in x.get('sksl', ''):
                    x['sksl'] = es2.rewrite(x['sksl'])
        if d['category'] not in KNOWN:
            d['category'] = CATEGORY.get(d['category'], 'other')
        # effects that need the layer's own turn are announced by load itself, so they stay as they are
        if not any(re.search(r'uniform[^;]*\borient\b', x.get('sksl', '')) for x in [d] + d.get('passes', [])):
            d['sksl'] = LAZY + d['sksl']
        keys.append(d['id'])
        info[d['id']] = dict(i, name=d['name'], category=d['category'])
        json.dump(d, open(f'{o.out}/{d["id"]}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(keys, open(o.out + '/index.json', 'w'))
    json.dump(info, open(o.out + '/../info.json', 'w'), ensure_ascii=False)
    print(len(keys), {w: sum(i['from'] == w for i in info.values()) for w in ('maki', 'tm', 'ours')})


if __name__ == '__main__':
    main()
