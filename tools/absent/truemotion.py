#!/usr/bin/env python3
"""Turns the shader effects of True Motion into effects AbsentMotion 5.7 can build in.

  truemotion.py --effects TM/assets/effects --absent AbsentMotion/assets/effects --out ab/tm --shard 0/4

Left out: what AbsentMotion already has (its foreign.json maps the same source id, or an effect has the same name), and what needs True Motion's
own engine: script effects, native stages, layer velocity.
"""
import argparse
import base64
import io
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'maki'))
import slim as Z  # noqa: E402
from PIL import Image  # noqa: E402

CATEGORY = {'matte': 'key', 'transform': 'move'}
KNOWN = {'color', 'drawing', 'blur', 'distort', 'procedural', '3d', 'move', 'repeat', 'key', 'opacity', 'text', 'other'}
ENGINE_ONLY = ('amzVelocity', 'amzPivot', 'amzScale', 'amzAngularVelocity', 'amzScaleVelocity', 'amzStartTime', 'amzEndTime', 'amzIteration')
ENGINE = {'size', 'time', 'layer', 'cropped', 'fromLayer', 'toLayer', 'duration', 'cycles', 'orient', 'visible', 'pixel', 'screen', 'beat', 'beatTime', 'beatIndex',
          'paletteSize', 'paletteSpread'}
QUAT = '''float4 amzEuler(float3 d){float3 a=radians(d)*.5,c=cos(a),s=sin(a);
return float4(s.x*c.y*c.z-c.x*s.y*s.z,c.x*s.y*c.z+s.x*c.y*s.z,c.x*c.y*s.z-s.x*s.y*c.z,c.x*c.y*c.z+s.x*s.y*s.z);}
'''


class Skip(Exception):
    pass


def euler(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1
    x, y, z, w = x / n, y / n, z / n, w / n
    s = max(-1, min(1, 2 * (w * y - z * x)))
    r = (math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)), math.asin(s), math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))
    return [round(math.degrees(a), 3) + 0.0 for a in r]


def small(png):
    """The engine takes pictures up to 1024 px; the shaders read them in 0 to 1, so a smaller copy works the same."""
    im = Image.open(io.BytesIO(base64.b64decode(png)))
    if max(im.size) <= 1024:
        return png
    im.thumbnail((1024, 1024), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, 'PNG', optimize=True)
    return base64.b64encode(b.getvalue()).decode()


def blank(src, call):
    """A buffer no stage writes is transparent."""
    while call in src:
        i = src.index(call)
        j, deep = i + len(call), 1
        while deep:
            deep += {'(': 1, ')': -1}.get(src[j], 0)
            j += 1
        src = src[:i] + 'half4(0.0)' + src[j:]
    return src


def swap(src, name, new):
    """Replaces uses of a uniform, not its declaration."""
    return re.sub(r'(?<![\w.])%s\b' % re.escape(name), new, src)


def split(src):
    """(head with every uniform line, the rest)"""
    uni = re.findall(r'^[ \t]*(?:layout\([^)]*\)[ \t]*)?uniform[^;]*;', src, re.M)
    rest = re.sub(r'^[ \t]*(?:layout\([^)]*\)[ \t]*)?uniform[^;]*;', '', src, flags=re.M)
    return uni, rest


def convert(d):
    stages = d.get('stages') or [{'sksl': d['sksl'], 'target': '', 'downsample': 1}]
    if d.get('legacyScript'):
        raise Skip('script')
    if any(not s.get('sksl') for s in stages):
        raise Skip('native stage')
    if len(stages) > 9:
        raise Skip('more than 8 passes')
    params, rules, heads = [], [], []
    for p in d['params']:
        u, t = p['shaderId'], p['type']
        q = {k: p[k] for k in ('label', 'section', 'min', 'max', 'step', 'percent') if k in p}
        if p.get('percent') and p.get('max', 0) > 100:
            q.pop('percent')
        if t == 'vector3':
            for k, a in enumerate('XYZ'):
                params.append(dict(q, id=u + a, type='float', label=f'{p["label"]} {a}', default=p['default'][k], min=p['componentMin'][k], max=p['componentMax'][k]))
            rules.append((u, f'float3({u}X,{u}Y,{u}Z)', f'uniform float {u}X,{u}Y,{u}Z;'))
        elif t == 'quaternion':
            e = euler(p['default'])
            for k, a in enumerate('XYZ'):
                params.append(dict(id=u + a, type='angle', label=f'{p["label"]} {a}', default=e[k], min=-3600, max=3600, step=1,
                                   **({'section': p['section']} if p.get('section') else {})))
            rules.append((u, f'amzEuler(float3({u}X,{u}Y,{u}Z))', f'uniform float {u}X,{u}Y,{u}Z;'))
            if QUAT not in heads:
                heads.append(QUAT)
        elif t == 'choice':
            vals = p['optionValues']
            q = {k: v for k, v in q.items() if k in ('label', 'section')}
            params.append(dict(q, id=u, type='choice', options=[str(o) or ' ' for o in p['options']], default=vals.index(p['default'])))
            if vals != list(range(len(vals))):
                e = ''.join(f'if({u}<{k}.5)return {float(v)};' for k, v in enumerate(vals[:-1]))
                rules.append((u, f'amzo_{u[5:]}()', f'uniform float {u};\nfloat amzo_{u[5:]}(){{{e}return {float(vals[-1])};}}'))
        elif t == 'point':
            q.pop('percent', None)
            params.append(dict(q, id=u, type='point', default=p['default']))
        else:
            params.append(dict(q, id=u, type=t, default=p['default']))
    images = {'amzt_' + t['id']: small(t['imageBase64']) for t in d['textures'] or [] if t.get('srcType') == 'image'}
    size = {'amzt_' + t['id']: (t['width'], t['height']) for t in d['textures'] or [] if t.get('srcType') == 'image'}
    out, seen = [], set()
    for k, s in enumerate(stages):
        n = float(s.get('downsample') or 1)
        n = int(min(max(n, 1), 8)) if k < len(stages) - 1 else 1
        uni, body = split(s['sksl'])
        body = re.sub(r'amzCoord=coord\*[\d.]+;', f'amzCoord=coord*{n}.0;', body)
        body = re.sub(r'(\.eval\(\(+float2\(uv\.x,1\.0-uv\.y\)\*screen\.zw\+screen\.xy\)/)[\d.]+', r'\g<1>%d.0' % n, body)
        for name, (w, h) in size.items():
            body = re.sub(r'(%s\.eval\(\(+float2\(uv\.x,1\.0-uv\.y\))\*float2\([\d.]+,[\d.]+\)' % name, r'\1', body)
        # a buffer nothing has written yet is transparent
        empty = [x for x in re.findall(r'uniform shader (amzt_\w+);', '\n'.join(uni)) if x not in seen and x not in size]
        for name in empty:
            body = blank(body, name + '.eval(')
            uni = [x for x in uni if not re.search(r'\b%s\b' % name, x)]
        for name in ENGINE_ONLY:
            if re.search(r'\b%s\b' % name, body):
                raise Skip('needs ' + name)
        if n > 1:
            # the engine scales these for a smaller pass, the shader wants them at full size
            for name, new in (('screen', f'(screen*{n}.0)'), ('size', f'(size*{n}.0)'),
                              ('fromLayer', f'(float3x3({n}.,0.,0.,0.,{n}.,0.,0.,0.,1.)*fromLayer)'),
                              ('toLayer', f'(toLayer*float3x3({1 / n},0.,0.,0.,{1 / n},0.,0.,0.,1.))')):
                body = swap(body, name, new)
        head = []
        for line in uni:
            names = [x.strip() for x in re.sub(r'^\s*(?:layout\([^)]*\)\s*)?uniform\s+\w+\s+', '', line).rstrip(';').split(',')]
            if any(x in ENGINE_ONLY for x in names):
                continue
            hit = next((r for r in rules if r[0] == names[0]), None)
            if hit:
                body = swap(body, hit[0], hit[1])
                line = hit[2]
            head.append(line.strip())
        ver = '#version 300\n' if '#version 300' in body else ''
        body = body.replace('#version 300', '')
        src = ver + '\n'.join(head) + '\n' + ''.join(h for h in heads if 'amzEuler' in body) + body
        if k < len(stages) - 1:
            t = 'amzt_' + s['target']
            if not s['target'] or t in seen or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}', t):
                raise Skip('pass target ' + s['target'])
            seen.add(t)
            out.append({'target': t, 'sksl': src, 'downsample': n})
        else:
            if s['target']:
                raise Skip('no final stage')
            final = src
    known = seen | set(images) | {'image', 'backdrop'}
    for src in [final] + [p['sksl'] for p in out]:
        for c in re.findall(r'uniform shader (\w+)', src):
            if c not in known:
                raise Skip('input ' + c)
    cat = d['category'].split('-', 1)[1]
    cat = CATEGORY.get(cat, cat)
    r = {'id': d['id'], 'name': re.sub(r'\s+', ' ', d['name']).strip(), 'description': d.get('description') or d['name'],
         'category': cat if cat in KNOWN else 'other', 'params': params, 'sksl': final}
    if out:
        r['passes'] = out
    if images:
        r['images'] = images
    if d.get('iterations'):
        r['repeat'] = 'amzp_' + d['iterations']
    return r


def light(r):
    """The same effect without the code nothing uses; pieces the optimiser cannot read stay as they are."""
    r = dict(r, passes=[dict(p) for p in r.get('passes', [])])
    n = 0
    for s in [r] + r['passes']:
        try:
            s['sksl'] = Z.slim(s['sksl'], {})
            n += 1
        except (ValueError, KeyError, IndexError, StopIteration, RecursionError):
            pass
    if not r['passes']:
        r.pop('passes')
    return r, n


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--effects', required=True)
    a.add_argument('--absent', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--shard', default='0/1')
    o = a.parse_args()
    i, n = map(int, o.shard.split('/'))
    read = lambda d, k: json.load(open(f'{d}/{k}.json'))  # noqa: E731
    have = read(o.absent, 'index')
    names = {read(o.absent, k)['name'].lower() for k in have}
    foreign = read(o.absent, 'foreign')
    log = []
    for w in ('raw', 'light'):
        os.makedirs(f'{o.out}/{w}/tm', exist_ok=True)
    for k in [k for k in read(o.effects, 'index') if k not in have][i::n]:
        d = read(o.effects, k)
        row = {'key': k, 'name': d['name']}
        try:
            if d.get('sourceId') in foreign or d['name'].lower() in names:
                raise Skip('AbsentMotion has it')
            if not d.get('sksl'):
                raise Skip('no shader')
            if d.get('dialect'):
                r = convert(d)
            else:
                r = {x: d[x] for x in ('id', 'name', 'description', 'category', 'params', 'sksl', 'aliases', 'presets') if d.get(x)}
            ids = {p['id'] for p in r['params']} | ENGINE
            for x in [r] + r.get('passes', []):
                for t, g in re.findall(r'uniform (\w+) ([^;]+);', x['sksl']):
                    for n in g.split(','):
                        if t != 'shader' and n.strip().split('[')[0] not in ids:
                            raise Skip('needs a 3D scene or a file of True Motion')
            json.dump(r, open(f'{o.out}/raw/tm/{k}.json', 'w'))
            r, row['slimmed'] = light(r)
            json.dump(r, open(f'{o.out}/light/tm-{k}.json', 'w'))
        except Skip as e:
            row['skip'] = str(e)
        log.append(row)
    json.dump(log, open(f'{o.out}/log{i}.json', 'w'))


if __name__ == '__main__':
    main()
