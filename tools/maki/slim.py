#!/usr/bin/env python3
"""Source optimiser for the SkSL that glsl2sksl.py writes.

slim(sksl, frozen) replaces the uniforms in `frozen` ({name: (param, value)}) with their values, folds constants,
removes branches that can no longer run and drops code nothing reads. The picture stays the same for those values;
the shader gets smaller, so the engine keeps less memory per effect.
"""
import math
import re

TOK = re.compile(r'\s+|//[^\n]*|/\*.*?\*/|(#[^\n]*)|((?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[fu]?)|([A-Za-z_]\w*)|'
                 r'(\+\+|--|<<=|>>=|<<|>>|<=|>=|==|!=|&&|\|\||\^\^|\+=|-=|\*=|/=|%=|[-+*/%<>=!&|^~?:;,.(){}\[\]])', re.S)
SCAL = {'float': 1, 'half': 1, 'int': 1, 'bool': 1}
VEC = {}
for n in (2, 3, 4):
    for a, b in (('vec', 'float'), ('float', 'float'), ('half', 'half'), ('ivec', 'int'), ('int', 'int'), ('bvec', 'bool'), ('bool', 'bool')):
        VEC[f'{a}{n}'] = (n, b)
MAT = {'mat2', 'mat3', 'mat4', 'float2x2', 'float3x3', 'float4x4', 'half3x3', 'half4x4', 'half2x2'}
TYPES = set(SCAL) | set(VEC) | MAT | {'void', 'shader'}
SAME = {'abs', 'floor', 'ceil', 'fract', 'sqrt', 'exp', 'log', 'exp2', 'log2', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'sign', 'normalize', 'min',
        'max', 'clamp', 'mix', 'pow', 'mod', 'radians', 'degrees', 'inversesqrt', 'saturate', 'reflect', 'round'}
FLOATS = {'dot', 'length', 'distance'}
PURE = SAME | FLOATS | {'step', 'smoothstep', 'cross', 'lessThan', 'greaterThan', 'any', 'all', 'not', 'equal', 'notEqual', 'lessThanEqual',
                        'greaterThanEqual', 'refract', 'unpremul', 'inverse', 'matrixCompMult', 'faceforward', 'transpose', 'determinant', 'sinh', 'cosh', 'tanh'}
PREC = {',': 0, '?': 2, '||': 3, '^^': 4, '&&': 5, '|': 6, '^': 7, '&': 8, '==': 9, '!=': 9, '<': 10, '>': 10, '<=': 10, '>=': 10, '<<': 11, '>>': 11,
        '+': 12, '-': 12, '*': 13, '/': 13, '%': 13}
ASSIGN = {'=', '+=', '-=', '*=', '/=', '%=', '<<=', '>>='}


# Expressions: ('num', value, 'float'|'int'|'bool'), ('id', name), ('bin', op, a, b), ('un', op, a), ('post', op, a), ('as', op, a, b),
# ('q', c, a, b), ('call', name, [args]), ('mcall', obj, name, [args]), ('mem', a, field), ('idx', a, i)
class Parser:
    def __init__(self, text):
        self.t, i = [], 0
        while i < len(text):
            m = TOK.match(text, i)
            if not m:
                raise ValueError('token ' + text[i:i + 30])
            i = m.end()
            if m.lastindex:
                self.t.append((m.lastindex, m.group(m.lastindex)))
        self.t.append((0, ''))
        self.i = 0

    @property
    def v(self):
        return self.t[self.i][1]

    def peek(self, k=1):
        return self.t[min(self.i + k, len(self.t) - 1)][1]

    def next(self):
        v = self.t[self.i][1]
        self.i += 1
        return v

    def eat(self, s):
        if self.v != s:
            raise ValueError(f'expected {s!r}, got {" ".join(x[1] for x in self.t[self.i:self.i + 8])!r}')
        self.i += 1

    def unit(self):
        out = []
        while self.t[self.i][0]:
            if self.t[self.i][0] == 1:
                out.append(('pre', self.next()))
                continue
            lay = ''
            if self.v == 'layout':
                self.next(), self.eat('('), self.next(), self.eat(')')
                lay = 'layout(color) '
            if self.v == 'uniform':
                self.next()
                t = self.next()
                names = []
                while True:
                    n = self.next()
                    if self.v == '[':
                        self.next()
                        n += f'[{self.next()}]'
                        self.eat(']')
                    names.append(n)
                    if self.next() == ';':
                        break
                out.append(['uni', lay, t, names])
                continue
            if self.v == 'struct':
                i = self.i
                while self.v != '}':
                    self.next()
                self.next(), self.eat(';')
                TYPES.add(self.t[i + 1][1])
                out.append(['raw', ''.join(x[1] + (' ' if x[0] == 3 else '') for x in self.t[i:self.i])])
                continue
            const = self.v == 'const'
            if const:
                self.next()
            t = self.next()
            if t not in TYPES:
                raise ValueError('type ' + t)
            if self.peek() == '(':
                name = self.next()
                self.eat('(')
                ps = []
                while self.v != ')':
                    q = ''
                    while self.v in ('in', 'out', 'inout', 'const'):
                        w = self.next()
                        q = w if w in ('out', 'inout') else q
                    pt = self.next()
                    if pt == 'void':
                        break
                    pn = self.next()
                    arr = None
                    if self.v == '[':
                        self.next()
                        arr = self.expr(1)
                        self.eat(']')
                    ps.append([q, pt, pn, arr])
                    if self.v == ',':
                        self.next()
                self.eat(')')
                if self.v == ';':
                    self.next()
                    out.append(['proto', t, name, ps])
                else:
                    out.append(['fn', t, name, ps, self.block()])
            else:
                out.append(self.decl(t, const))
        return out

    def decl(self, t, const):
        ds = []
        while True:
            n, arr, init = self.next(), None, None
            if self.v == '[':
                self.next()
                arr = self.expr(1)
                self.eat(']')
            if self.v == '=':
                self.next()
                init = self.expr(1)
            ds.append([n, arr, init])
            if self.next() == ';':
                return ['decl', const, t, ds]

    def block(self):
        self.eat('{')
        out = []
        while self.v != '}':
            out.append(self.stmt())
        self.next()
        return ['block', out]

    def stmt(self):
        v = self.v
        if v == '{':
            return self.block()
        if v == ';':
            self.next()
            return ['block', []]
        if v == 'if':
            self.next(), self.eat('(')
            c = self.expr()
            self.eat(')')
            a, b = self.stmt(), None
            if self.v == 'else':
                self.next()
                b = self.stmt()
            return ['if', c, a, b]
        if v == 'for':
            self.next(), self.eat('(')
            init = self.simple()
            c = None if self.v == ';' else self.expr()
            self.eat(';')
            s = None if self.v == ')' else self.expr()
            self.eat(')')
            return ['for', init, c, s, self.stmt()]
        if v == 'return':
            self.next()
            e = None if self.v == ';' else self.expr()
            self.eat(';')
            return ['ret', e]
        if v in ('break', 'continue', 'discard'):
            self.next(), self.eat(';')
            return ['jump', v]
        if v in ('while', 'do', 'switch', 'struct'):
            raise ValueError('unsupported ' + v)
        return self.simple()

    def simple(self):
        if self.v == ';':
            self.next()
            return ['block', []]
        const = self.v == 'const'
        if const:
            self.next()
        if self.v in TYPES and self.t[self.i + 1][0] == 3:
            return self.decl(self.next(), const)
        e = self.expr()
        self.eat(';')
        return ['ex', e]

    def expr(self, lo=0):
        a = self.unary()
        while True:
            op = self.v
            if op in ASSIGN and lo <= 1:
                self.next()
                a = ('as', op, a, self.expr(1))
            elif op == '?' and lo <= 2:
                self.next()
                x = self.expr(1)
                self.eat(':')
                a = ('q', a, x, self.expr(1 if lo <= 1 else 2))
            elif op in PREC and op != '?' and PREC[op] >= lo and self.t[self.i][0] == 4:
                self.next()
                a = ('bin', op, a, self.expr(PREC[op] + 1))
            else:
                return a

    def unary(self):
        k, v = self.t[self.i]
        if v in ('-', '+', '!', '~', '++', '--'):
            self.next()
            a = self.unary()
            if v == '+':
                return a
            return ('un', v, a)
        self.next()
        if k == 2:
            v = v.rstrip('fu')
            a = ('num', float(v), 'float') if '.' in v or 'e' in v.lower() else ('num', int(v), 'int')
        elif v == '(':
            a = self.expr()
            self.eat(')')
        elif v in ('true', 'false'):
            a = ('num', v == 'true', 'bool')
        elif k == 3:
            a = ('call', v, self.args()) if self.v == '(' else ('id', v)
            if self.v == '[' and v in TYPES:
                raise ValueError('array constructor')
        else:
            raise ValueError('expression at ' + v)
        while True:
            v = self.v
            if v == '.':
                self.next()
                f = self.next()
                a = ('mcall', a, f, self.args()) if self.v == '(' else ('mem', a, f)
            elif v == '[':
                self.next()
                a = ('idx', a, self.expr())
                self.eat(']')
            elif v in ('++', '--'):
                self.next()
                a = ('post', v, a)
            else:
                return a

    def args(self):
        self.eat('(')
        out = []
        while self.v != ')':
            out.append(self.expr(1))
            if self.v == ',':
                self.next()
        self.next()
        return out


# ---------------------------------------------------------------- printing
def num(v, t):
    if t == 'bool':
        return 'true' if v else 'false'
    if t == 'int':
        return str(int(v))
    s = f'{v:.8g}'
    if 'e' in s:
        m, x = s.split('e')
        s = f'{m if "." in m else m + "."}e{int(x)}'
    elif '.' not in s:
        s += '.'
    return s[1:] if s.startswith('0.') and len(s) > 2 else '-' + s[2:] if s.startswith('-0.') and len(s) > 3 else s


def show(e, lo=0):
    k = e[0]
    if k == 'num':
        s = num(e[1], e[2])
        return f'({s})' if s[0] == '-' and lo > 2 else s
    if k == 'id':
        return e[1]
    if k == 'bin':
        p = PREC[e[1]]
        b = show(e[3], p + 1)
        s = show(e[2], p) + e[1] + (' ' if e[1] in '+-' and b[0] == e[1] else '') + b
        return f'({s})' if p < lo else s
    if k == 'un':
        a = show(e[2], 14)
        s = e[1] + (' ' if a[0] == e[1][-1] else '') + a
        return f'({s})' if lo > 14 or (lo > 2 and e[1] == '-') else s
    if k == 'post':
        return show(e[2], 15) + e[1]
    if k == 'as':
        s = show(e[2], 15) + e[1] + show(e[3], 1)
        return f'({s})' if lo > 1 else s
    if k == 'q':
        s = show(e[1], 3) + '?' + show(e[2], 1) + ':' + show(e[3], 2)
        return f'({s})' if lo > 2 else s
    if k == 'call':
        return e[1] + '(' + ','.join(show(a, 1) for a in e[2]) + ')'
    if k == 'mcall':
        return show(e[1], 15) + '.' + e[2] + '(' + ','.join(show(a, 1) for a in e[3]) + ')'
    if k == 'mem':
        return show(e[1], 15) + '.' + e[2]
    return show(e[1], 15) + '[' + show(e[2]) + ']'


def put(s, bare=False):
    k = s[0]
    if k == 'block':
        return '{' + ''.join(map(put, s[1])) + '}'
    if k == 'decl':
        return ('const ' if s[1] else '') + s[2] + ' ' + ','.join(
            n + (f'[{show(a)}]' if a else '') + ('=' + show(i, 1) if i is not None else '') for n, a, i in s[3]) + ';'
    if k == 'ex':
        return show(s[1]) + ';'
    if k == 'ret':
        return 'return' + (' ' + show(s[1]) if s[1] is not None else '') + ';'
    if k == 'jump':
        return s[1] + ';'
    if k == 'if':
        a = s[2]
        while a[0] == 'block' and len(a[1]) == 1 and a[1][0][0] != 'decl' and not (s[3] and a[1][0][0] in ('if', 'for')):
            a = a[1][0]
        r = f'if({show(s[1])}){put(a)}'
        if s[3]:
            b = s[3]
            while b[0] == 'block' and len(b[1]) == 1 and b[1][0][0] != 'decl':
                b = b[1][0]
            t = put(b)
            r += 'else' + ('' if t[0] == '{' else ' ') + t
        return r
    if k == 'for':
        i = put(s[1]) if s[1] != ['block', []] else ';'
        return f'for({i}{show(s[2]) if s[2] else ""};{show(s[3]) if s[3] else ""}){put(s[4])}'
    raise ValueError(k)


def put_unit(u):
    out = []
    for g in u:
        if g[0] in ('pre', 'raw'):
            out.append(g[1])
        elif g[0] == 'uni':
            if g[3]:
                out.append(f'{g[1]}uniform {g[2]} {",".join(g[3])};')
        elif g[0] in ('fn', 'proto'):
            ps = ','.join((q + ' ' if q else '') + t + ' ' + n + (f'[{show(a)}]' if a else '') for q, t, n, a in g[3])
            out.append(f'{g[1]} {g[2]}({ps})' + (put(g[4]) if g[0] == 'fn' else ';'))
        else:
            out.append(put(g))
    s = '\n'.join(out)
    return re.sub(r'\bhalf4 main\(float2 (\w+)\)', r'half4 main(float2 \1)', s)


# ---------------------------------------------------------------- walking
def kids(e):
    k = e[0]
    if k in ('num', 'id'):
        return []
    if k in ('bin', 'as'):
        return [e[2], e[3]]
    if k in ('un', 'post'):
        return [e[2]]
    if k == 'q':
        return [e[1], e[2], e[3]]
    if k == 'call':
        return e[2]
    if k == 'mcall':
        return [e[1]] + e[3]
    if k == 'mem':
        return [e[1]]
    return [e[1], e[2]]


def rebuild(e, c):
    k = e[0]
    if k in ('num', 'id'):
        return e
    if k in ('bin', 'as'):
        return (k, e[1], c[0], c[1])
    if k in ('un', 'post'):
        return (k, e[1], c[0])
    if k == 'q':
        return ('q', c[0], c[1], c[2])
    if k == 'call':
        return ('call', e[1], c)
    if k == 'mcall':
        return ('mcall', c[0], e[2], c[1:])
    if k == 'mem':
        return ('mem', c[0], e[2])
    return ('idx', c[0], c[1])


def walk(e, f):
    f(e)
    for x in kids(e):
        walk(x, f)


def exprs(s, f):
    """Calls f on every top expression in a statement."""
    k = s[0]
    if k == 'block':
        for x in s[1]:
            exprs(x, f)
    elif k == 'decl':
        for d in s[3]:
            for e in (d[1], d[2]):
                if e is not None:
                    f(e)
    elif k == 'ex' or k == 'ret':
        if s[1] is not None:
            f(s[1])
    elif k == 'if':
        f(s[1])
        exprs(s[2], f)
        if s[3]:
            exprs(s[3], f)
    elif k == 'for':
        exprs(s[1], f)
        for e in (s[2], s[3]):
            if e is not None:
                f(e)
        exprs(s[4], f)


def root(e):
    while e[0] in ('mem', 'idx'):
        e = e[1]
    return e[1] if e[0] == 'id' else None


def isnum(e, v=None):
    return e[0] == 'num' and (v is None or (e[2] != 'bool' and e[1] == v))


def vecval(e):
    """The numbers of a constant scalar or vector constructor, or None."""
    if e[0] == 'num' and e[2] != 'bool':
        return [e[1]]
    if e[0] == 'call' and e[1] in VEC and VEC[e[1]][1] in ('float', 'half', 'int'):
        n, out = VEC[e[1]][0], []
        for a in e[2]:
            v = vecval(a)
            if v is None:
                return None
            out += v
        if len(out) == 1:
            out *= n
        return out if len(out) == n else None
    return None


FN = {'abs': abs, 'floor': math.floor, 'ceil': math.ceil, 'sqrt': math.sqrt, 'sin': math.sin, 'cos': math.cos, 'exp': math.exp, 'log': math.log,
      'fract': lambda a: a - math.floor(a), 'sign': lambda a: (a > 0) - (a < 0), 'min': min, 'max': max, 'pow': lambda a, b: a ** b,
      'clamp': lambda a, b, c: min(max(a, b), c), 'mix': lambda a, b, c: a * (1 - c) + b * c, 'step': lambda a, b: float(b >= a),
      'mod': lambda a, b: a - b * math.floor(a / b), 'radians': math.radians, 'tan': math.tan, 'exp2': lambda a: 2 ** a,
      'smoothstep': lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(max((x - a) / (b - a), 0), 1))}


class Slim:
    def __init__(self, unit, frozen, protect=()):
        self.u = unit
        self.protect = set(protect)
        self.const = {}                    # global name -> expression
        for g in unit:
            if g[0] == 'uni':
                keep = []
                for n in g[3]:
                    if n in frozen:
                        self.const[n] = value(frozen[n][0], frozen[n][1], g[2])
                    else:
                        keep.append(n)
                g[3] = keep

    # -- facts about the whole program
    def facts(self):
        self.fns = {}
        self.gtype = {}
        for g in self.u:
            if g[0] == 'fn':
                self.fns.setdefault(g[2], []).append(g)
            elif g[0] == 'uni':
                for n in g[3]:
                    self.gtype[n.split('[')[0]] = 'array' if '[' in n else g[2]
            elif g[0] == 'decl':
                for n, a, _ in g[3]:
                    self.gtype[n] = 'array' if a else g[2]
        self.pure = {}

    def fpure(self, name, n):
        fs = [f for f in self.fns.get(name, []) if len(f[3]) == n]
        if not fs:
            return name in PURE or name in TYPES
        key = (name, n)
        if key in self.pure:
            return self.pure[key]
        self.pure[key] = True
        ok = True
        for f in fs:
            if any(p[0] for p in f[3]):
                ok = False
            local = {p[2] for p in f[3]}

            def decls(s):
                if s[0] == 'decl':
                    local.update(d[0] for d in s[3])
                for x in s[1:]:
                    if isinstance(x, list):
                        if x and isinstance(x[0], str):
                            decls(x)
                        else:
                            for y in x:
                                if isinstance(y, list) and y and isinstance(y[0], str) and y[0] in ('block', 'decl', 'if', 'for', 'ex', 'ret', 'jump'):
                                    decls(y)
            decls(f[4])
            bad = []

            def look(e):
                def v(x):
                    if x[0] == 'as' or x[0] == 'post' or (x[0] == 'un' and x[1] in ('++', '--')):
                        if root(x[2]) not in local:
                            bad.append(1)
                    elif x[0] == 'call' and not self.fpure(x[1], len(x[2])):
                        # a call with out arguments into locals only is still pure from outside
                        gs = [h for h in self.fns.get(x[1], []) if len(h[3]) == len(x[2])]
                        if not gs or any(self.writes_global(h) for h in gs) or any(
                                p[0] and root(a) not in local for h in gs for p, a in zip(h[3], x[2])):
                            bad.append(1)
                walk(e, v)
            exprs(f[4], look)
            ok = ok and not bad
        self.pure[key] = ok
        return ok

    def writes_global(self, f):
        hit = []
        names = {p[2] for p in f[3]}

        def look(e):
            def v(x):
                if (x[0] == 'as' or x[0] == 'post' or (x[0] == 'un' and x[1] in ('++', '--'))) and root(x[2]) in self.gtype and root(x[2]) not in names:
                    hit.append(1)
                if x[0] == 'call':
                    for h in self.fns.get(x[1], []):
                        if h is not f and self.writes_global(h):
                            hit.append(1)
            walk(e, v)
        exprs(f[4], look)
        return bool(hit)

    def effect_free(self, e):
        ok = [True]

        def v(x):
            if x[0] in ('as', 'post') or (x[0] == 'un' and x[1] in ('++', '--')) or (x[0] == 'call' and not self.fpure(x[1], len(x[2]))) or \
                    (x[0] == 'mcall' and x[2] != 'eval'):
                ok[0] = False
        walk(e, v)
        return ok[0]

    # -- types, None when not sure
    def ty(self, e, env):
        k = e[0]
        if k == 'num':
            return e[2]
        if k == 'id':
            for d in reversed(env):
                if e[1] in d:
                    return d[e[1]][0]
            return norm(self.gtype.get(e[1]))
        if k == 'call':
            n = e[1]
            if n in TYPES:
                return norm(n)
            if n in self.fns:
                r = {f[1] for f in self.fns[n]}
                if len(r) == 1:
                    return norm(r.pop())
                ts = [self.ty(a, env) for a in e[2]]
                for f in self.fns[n]:
                    if [norm(p[1]) for p in f[3]] == ts:
                        return norm(f[1])
                return None
            if n in SAME:
                ts = [self.ty(a, env) for a in e[2]]
                return ts[0]
            if n in FLOATS:
                return 'float'
            if n == 'smoothstep' or n == 'step':
                return self.ty(e[2][-1], env)
            if n == 'cross':
                return 'vec3'
            return None
        if k == 'mcall':
            return 'vec4'
        if k == 'mem':
            t = self.ty(e[1], env)
            if t in VEC:
                b = VEC[t][1]
                return b if len(e[2]) == 1 else {'float': 'vec', 'int': 'ivec', 'bool': 'bvec'}.get(b, '?') + str(len(e[2]))
            return None
        if k == 'bin':
            if e[1] in ('==', '!=', '<', '>', '<=', '>=', '&&', '||', '^^'):
                return 'bool'
            if e[1] == ',':
                return self.ty(e[3], env)
            a, b = self.ty(e[2], env), self.ty(e[3], env)
            if a is None or b is None or a == 'array' or b == 'array':
                return None
            if a in MAT or b in MAT:
                return a if a == b or b == 'float' else b if a == 'float' else (a if a in VEC else b if b in VEC else None)
            return b if a in SCAL else a
        if k == 'un':
            return self.ty(e[2], env)
        if k == 'q':
            return self.ty(e[2], env) or self.ty(e[3], env)
        if k in ('as', 'post'):
            return self.ty(e[2], env)
        if k == 'idx':
            t = self.ty(e[1], env)
            return VEC[t][1] if t in VEC else {'mat2': 'vec2', 'mat3': 'vec3', 'mat4': 'vec4'}.get(t)
        return None

    # -- expression folding
    def fold(self, e, env, lhs=False):
        k = e[0]
        if k == 'num':
            return e
        if k == 'id':
            if lhs:
                return e
            for d in reversed(env):
                if e[1] in d:
                    c = d[e[1]][1]
                    return self.hit(c) if c is not None else e
            c = self.const.get(e[1])
            return self.hit(c) if c is not None else e
        if k == 'as':
            a, b = self.fold(e[2], env, True), self.fold(e[3], env)
            if self.effect_free(a):
                if e[1] == '=' and a == b:
                    return self.hit(a)
                if e[1] in ('+=', '-=') and vecval(b) and not any(vecval(b)) or e[1] in ('*=', '/=') and vecval(b) and all(x == 1 for x in vecval(b)):
                    return self.hit(a)
            return ('as', e[1], a, b)
        if k in ('post',) or (k == 'un' and e[1] in ('++', '--')):
            return (k, e[1], self.fold(e[2], env, True))
        if k == 'mem':
            a = self.fold(e[1], env, lhs)
            if not lhs:
                v = vecval(a) if a[0] == 'call' else None
                if v:
                    try:
                        ix = [('xyzw' if c in 'xyzw' else 'rgba').index(c) for c in e[2]]
                        b = 'int' if VEC[a[1]][1] == 'int' else 'float'
                        r = [v[i] for i in ix]
                        return self.hit(('num', r[0], b) if len(r) == 1 else ('call', ('ivec' if b == 'int' else 'vec') + str(len(r)), [('num', x, b) for x in r]))
                    except (ValueError, IndexError):
                        pass
                if a[0] == 'mem' and self.ty(a[1], env) in VEC and set(e[2]) <= set('xyzwrgba'):
                    try:
                        return self.hit(('mem', a[1], ''.join(a[2][('xyzw' if c in 'xyzw' else 'rgba').index(c)] for c in e[2])))
                    except IndexError:
                        pass
            return ('mem', a, e[2])
        if k == 'idx':
            return ('idx', self.fold(e[1], env, lhs), self.fold(e[2], env))
        if k == 'q':
            c = self.fold(e[1], env)
            if c[0] == 'num':
                return self.hit(self.fold(e[2] if c[1] else e[3], env))
            a, b = self.fold(e[2], env), self.fold(e[3], env)
            return self.hit(a) if a == b and self.effect_free(c) else ('q', c, a, b)
        if k == 'call':
            outs = [False] * len(e[2])
            for f in self.fns.get(e[1], []):
                if len(f[3]) == len(e[2]):
                    outs = [o or bool(p[0]) for o, p in zip(outs, f[3])]
            return self.call(('call', e[1], [self.fold(a, env, o) for a, o in zip(e[2], outs)]), env)
        c = [self.fold(x, env) for x in kids(e)]
        e = rebuild(e, c)
        if k == 'un':
            a = e[2]
            if a[0] == 'num':
                if e[1] == '!':
                    return self.hit(('num', not a[1], 'bool'))
                if e[1] == '-':
                    return ('num', -a[1], a[2])
            v = vecval(a)
            if e[1] == '-' and v and a[0] == 'call':
                return self.hit(('call', a[1], [('num', -x, 'int' if VEC[a[1]][1] == 'int' else 'float') for x in v]))
            if e[1] == '-' and a[0] == 'un' and a[1] == '-':
                return self.hit(a[2])
        if k == 'bin':
            return self.binary(e, env)
        return e

    def hit(self, e):
        self.changed = True
        return e

    def binary(self, e, env):
        _, op, a, b = e
        if op in ('&&', '||'):
            for x, y, first in ((a, b, True), (b, a, False)):
                if x[0] == 'num':
                    if bool(x[1]) == (op == '&&'):
                        return self.hit(y)
                    if first or self.effect_free(y):
                        return self.hit(('num', op == '||', 'bool'))
            return e
        if a[0] == 'num' and b[0] == 'num' and a[2] == b[2]:
            x, y, t = a[1], b[1], a[2]
            if op in ('==', '!=', '<', '>', '<=', '>='):
                return self.hit(('num', {'==': x == y, '!=': x != y, '<': x < y, '>': x > y, '<=': x <= y, '>=': x >= y}[op], 'bool'))
            if t in ('float', 'int') and op in '+-*' or op == '/' and y and t == 'float':
                return self.hit(('num', x + y if op == '+' else x - y if op == '-' else x * y if op == '*' else x / y, t))
            if t == 'int' and y and op in '/%':
                q = int(x / y)
                return self.hit(('num', q if op == '/' else x - q * y, 'int'))
            return e
        if op in ('+', '-', '*', '/'):
            va, vb = vecval(a), vecval(b)
            if va and vb and (a[0] == 'call' or b[0] == 'call'):
                ts = [VEC[x[1]] for x in (a, b) if x[0] == 'call']
                n = ts[0][0]
                if all(t == ts[0] for t in ts) and ts[0][1] != 'int' and (op != '/' or all(vb)):
                    x, y = va * n if len(va) == 1 else va, vb * n if len(vb) == 1 else vb
                    r = [p + q if op == '+' else p - q if op == '-' else p * q if op == '*' else p / q for p, q in zip(x, y)]
                    return self.hit(vec(n, r))
            ta, tb = self.ty(a, env), self.ty(b, env)
            # identities; the result must keep the wider type
            one = 1 if op in '*/' else 0
            if vb and all(x == one for x in vb) and (b[0] == 'num' or ta == tb and ta) and ta not in MAT:
                return self.hit(a)
            if op in '+*' and va and all(x == one for x in va) and (a[0] == 'num' or ta == tb and ta) and tb not in MAT:
                return self.hit(b)
            if op == '*' or op == '/' and va and not any(va):
                for x, v, y in ((a, va, b), (b, vb, a)):
                    if v and not any(v) and self.effect_free(y) and not (op == '/' and x is b):
                        t = self.ty(e, env)
                        if t in ('float', 'int'):
                            return self.hit(('num', 0.0 if t == 'float' else 0, t))
                        if t in ('vec2', 'vec3', 'vec4'):
                            return self.hit(vec(int(t[3]), [0.0]))
            if op == '-' and va and not any(va) and a[0] == 'num' and tb:
                return ('un', '-', b)
            if b[0] == 'num' and b[2] == 'float' and a[0] == 'bin' and a[3][0] == 'num' and a[3][2] == 'float':
                p, q = a[3][1], b[1]
                if op in '+-' and a[1] in '+-':
                    r = (p if a[1] == '+' else -p) + (q if op == '+' else -q)
                    r = 0.0 if abs(r) < 1e-12 else r
                    return self.hit(('bin', '+' if r >= 0 else '-', a[2], ('num', abs(r), 'float')))
                if op == '/' and a[1] == '*' and q:
                    return self.hit(('bin', '*', a[2], ('num', p / q, 'float')))
                if op == '*' and a[1] == '/' and p:
                    return self.hit(('bin', '*', a[2], ('num', q / p, 'float')))
            # x*c1*c2 -> x*(c1*c2)
            if op == '*' and b[0] == 'num' and b[2] == 'float' and a[0] == 'bin' and a[1] == '*' and a[3][0] == 'num' and a[3][2] == 'float':
                return self.hit(('bin', '*', a[2], ('num', a[3][1] * b[1], 'float')))
        return e

    def call(self, e, env):
        n, a = e[1], e[2]
        if n in self.fns:
            fs = [f for f in self.fns[n] if len(f[3]) == len(a)]
            ts = [self.ty(x, env) for x in a]
            if len(self.fns[n]) > 1:
                self.sigs.setdefault(n, set()).add(None if None in ts else tuple(ts))
            return self.inline(e, fs, ts, env)
        if n in ('float', 'half', 'int', 'bool') and len(a) == 1:
            if a[0][0] == 'num':
                v = a[0][1]
                return self.hit(('num', bool(v) if n == 'bool' else int(v) if n == 'int' else float(v), 'float' if n == 'half' else n))
            if self.ty(a[0], env) == n:
                return self.hit(a[0])
        if n in VEC and VEC[n][1] in ('float', 'half'):
            v = vecval(e)
            if v:
                r = vec(VEC[n][0], v)
                return e if r == e else self.hit(r) if n.startswith(('vec', 'float')) else e
            if len(a) == 1 and self.ty(a[0], env) == norm(n):
                return self.hit(a[0])
        vs = [vecval(x) for x in a]
        if n == 'pow' and vs[1] and all(x == 1 for x in vs[1]) and a[0][0] == 'call' and (
                a[0][1] == 'abs' or a[0][1] == 'max' and vecval(a[0][2][1]) and min(vecval(a[0][2][1])) >= 0):
            return self.hit(a[0])
        if n == 'abs' and a[0][0] == 'call' and (a[0][1] == 'max' and vecval(a[0][2][1]) and min(vecval(a[0][2][1])) >= 0 or
                                                 a[0][1] == 'clamp' and vecval(a[0][2][1]) and min(vecval(a[0][2][1])) >= 0):
            return self.hit(a[0])
        if n in FN and all(vs):
            m = max(map(len, vs))
            if all(x[0] == 'num' and x[2] == 'float' or x[0] == 'call' and VEC[x[1]][1] == 'float' for x in a):
                try:
                    r = [float(FN[n](*(v[i % len(v)] for v in vs))) for i in range(m)]
                    if all(math.isfinite(x) for x in r):
                        return self.hit(('num', r[0], 'float') if m == 1 else vec(m, r))
                except (ValueError, ZeroDivisionError, OverflowError, TypeError):
                    pass
        if n == 'mix' and vs[2]:
            ta, tb = self.ty(a[0], env), self.ty(a[1], env)
            if ta == tb and ta:
                if not any(vs[2]) and self.effect_free(a[1]):
                    return self.hit(a[0])
                if all(x == 1 for x in vs[2]) and self.effect_free(a[0]):
                    return self.hit(a[1])
        if n == 'mix' and a[0] == a[1] and self.effect_free(a[2]) and self.effect_free(a[0]):
            return self.hit(a[0])
        if n in FLOATS and vs[0] and not any(vs[0]) and (n == 'length' or n == 'dot' and self.effect_free(a[1])):
            return self.hit(('num', 0.0, 'float'))
        if n == 'dot' and vs[1] and not any(vs[1]) and self.effect_free(a[0]):
            return self.hit(('num', 0.0, 'float'))
        return e

    def inline(self, e, fs, ts, env):
        """Small functions that only return an expression are written out at the call."""
        if len(fs) > 1:
            fs = [f for f in fs if [norm(p[1]) for p in f[3]] == ts]
        if len(fs) != 1 or fs[0][2] == 'main':
            return e
        f, a = fs[0], e[2]
        b = f[4][1]
        if len(b) != 1 or b[0][0] != 'ret' or b[0][1] is None or any(p[0] or p[3] for p in f[3]):
            return e
        x = b[0][1]
        if [norm(p[1]) for p in f[3]] != ts or not self.effect_free(x) or self.ty(x, [{p[2]: (norm(p[1]), None) for p in f[3]}]) != norm(f[1]):
            return e
        n, names = {}, {p[2] for p in f[3]}
        self_call = []

        def v(y):
            if y[0] == 'id':
                n[y[1]] = n.get(y[1], 0) + 1
            elif y[0] == 'call' and y[1] in self.fns:
                self_call.append(y[1])
        walk(x, v)
        if f[2] in self_call or len(show(x)) > 70 or any(k in d for k in n if k not in names for d in env):
            return e
        for p, y in zip(f[3], a):
            if not self.effect_free(y) or n.get(p[2], 0) > 1 and not (y[0] in ('num', 'id') or y[0] == 'mem' and y[1][0] == 'id'):
                return e
        m = {p[2]: y for p, y in zip(f[3], a)}

        def sub(y):
            return m.get(y[1], y) if y[0] == 'id' else rebuild(y, [sub(k) for k in kids(y)]) if kids(y) else y
        return self.hit(sub(x))

    # -- statements
    def stmts(self, s, env, wr):
        """Folds a statement; returns a list of statements."""
        k = s[0]
        if k == 'block':
            out = []
            env.append({})
            for x in s[1]:
                r = self.stmts(x, env, wr)
                out += r
                if r and r[-1][0] in ('ret', 'jump'):
                    if x is not s[1][-1]:
                        self.changed = True
                    break
            env.pop()
            # only the bodies of if and for need the braces; a bare block stays when it declares names
            return [['block', out]]
        if k == 'decl':
            ds = []
            for n, a, i in s[3]:
                if a is not None:
                    a = self.fold(a, env)
                if i is not None:
                    i = self.fold(i, env)
                t = 'array' if a else norm(s[2])
                c = None
                if i is not None and not a and wr.get(n, 0) == 0:
                    if i[0] == 'num' and (i[2] == t) or i[0] == 'call' and vecval(i) and norm(i[1]) == t and len(set(vecval(i))) == 1:
                        c = i
                    elif i[0] == 'id' and self.ty(i, env) == t and self.steady(i[1], env, wr):
                        c = i
                    elif i[0] == 'call' and vecval(i) and norm(i[1]) == t:
                        c = i
                env[-1][n] = (t, c)
                ds.append([n, a, i])
            return [['decl', s[1], s[2], ds]]
        if k == 'ex':
            e = self.fold(s[1], env)
            if self.effect_free(e):
                self.changed = True
                return []
            return [['ex', e]]
        if k == 'ret':
            return [['ret', self.fold(s[1], env) if s[1] is not None else None]]
        if k == 'jump':
            return [s]
        if k == 'if':
            c = self.fold(s[1], env)
            if c[0] == 'num':
                self.changed = True
                b = s[2] if c[1] else s[3]
                if b is None:
                    return []
                b = self.stmts(b if b[0] == 'block' else ['block', [b]], env, wr)[0]
                return b[1] if not any(x[0] == 'decl' for x in b[1]) else [b]
            a = self.stmts(s[2] if s[2][0] == 'block' else ['block', [s[2]]], env, wr)[0]
            b = self.stmts(s[3] if s[3][0] == 'block' else ['block', [s[3]]], env, wr)[0] if s[3] else None
            if b and not b[1]:
                b = None
            if not a[1] and not b:
                if self.effect_free(c):
                    self.changed = True
                    return []
            elif not a[1]:
                a, b, c = b, None, ('un', '!', c)
            return [['if', c, a, b]]
        if k == 'for':
            env.append({})
            i = self.stmts(s[1], env, wr)
            i = i[0] if i else ['block', []]
            for d in env[-1]:
                env[-1][d] = (env[-1][d][0], None)
            c = self.fold(s[2], env) if s[2] else None
            st = self.fold(s[3], env) if s[3] else None
            b = self.stmts(s[4] if s[4][0] == 'block' else ['block', [s[4]]], env, wr)[0]
            env.pop()
            if not b[1] and i[0] in ('decl', 'block'):
                self.changed = True
                return []
            return [['for', i, c, st, b]]
        raise ValueError(k)

    def steady(self, n, env, wr):
        for d in reversed(env):
            if n in d:
                return wr.get(n, 0) == 0
        return n in self.gtype and self.gwr.get(n, 0) == 0

    def writes(self, body, params=()):
        """How often each name is written inside a body, declarations with the same name twice count as written."""
        w, seen = {}, set(params)

        def look(e):
            def v(x):
                if x[0] in ('as', 'post') or (x[0] == 'un' and x[1] in ('++', '--')):
                    r = root(x[2])
                    w[r] = w.get(r, 0) + 1
                if x[0] == 'call':
                    for f in self.fns.get(x[1], []):
                        if len(f[3]) == len(x[2]):
                            for p, a in zip(f[3], x[2]):
                                if p[0]:
                                    w[root(a)] = w.get(root(a), 0) + 1
            walk(e, v)

        def decls(s):
            if s[0] == 'decl':
                for d in s[3]:
                    if d[0] in seen:
                        w[d[0]] = w.get(d[0], 0) + 1
                    seen.add(d[0])
            elif s[0] == 'block':
                for x in s[1]:
                    decls(x)
            elif s[0] == 'if':
                decls(s[2])
                if s[3]:
                    decls(s[3])
            elif s[0] == 'for':
                decls(s[1]), decls(s[4])
        exprs(body, look)
        decls(body)
        return w

    def step(self):
        self.changed = False
        self.sigs = {}
        self.facts()
        fns = [g for g in self.u if g[0] == 'fn']
        self.gwr = {}
        for f in fns:
            own = {p[2] for p in f[3]}
            for n, c in self.writes(f[4]).items():
                if n in self.gtype and n not in own:
                    self.gwr[n] = self.gwr.get(n, 0) + c
        # constant globals
        for g in self.u:
            if g[0] == 'decl':
                keep = []
                for n, a, i in g[3]:
                    if i is not None:
                        i = self.fold(i, [])
                    if not a and i is not None and not self.gwr.get(n) and vecval(i):
                        self.const[n] = i if i[0] == 'num' and i[2] == norm(g[2]) or i[0] == 'call' and norm(i[1]) == norm(g[2]) else None
                        if self.const[n] is None:
                            del self.const[n]
                    keep.append([n, a, i])
                g[3] = keep
        # globals set once, at the top of main, to a constant
        main = next(f for f in fns if f[2] == 'main')
        for s in main[4][1]:
            if s[0] == 'ex' and s[1][0] == 'as' and s[1][1] == '=' and s[1][2][0] == 'id':
                n, v = s[1][2][1], s[1][3]
                if n in self.gtype and self.gwr.get(n) == 1 and n not in self.const:
                    v = self.fold(v, [])
                    if vecval(v) and (norm(v[1]) if v[0] == 'call' else v[2]) == norm(self.gtype[n]):
                        self.const[n] = v
                        self.changed = True
        self.args()
        for f in fns:
            wr = self.writes(f[4], [p[2] for p in f[3]])
            env = [{p[2]: ('array' if p[3] else norm(p[1]), None) for p in f[3]}]
            f[4] = self.stmts(f[4], env, wr)[0]
            f[4] = self.flat(f[4])
        self.dead()
        return self.changed

    def flat(self, b):
        """Blocks that declare nothing go into the block around them."""
        out = []
        for s in b[1]:
            if s[0] == 'block':
                s = self.flat(s)
                if any(x[0] == 'decl' for x in s[1]):
                    out.append(s)
                else:
                    out += s[1]
            elif s[0] == 'if':
                out.append(['if', s[1], self.flat(s[2]), self.flat(s[3]) if s[3] else None])
            elif s[0] == 'for':
                out.append(['for', s[1], s[2], s[3], self.flat(s[4])])
            else:
                out.append(s)
        return ['block', out]

    def args(self):
        """A parameter that gets the same constant at every call becomes that constant."""
        calls = {}

        def look(e):
            def v(x):
                if x[0] == 'call' and x[1] in self.fns:
                    calls.setdefault(x[1], []).append(x)
            walk(e, v)
        for g in self.u:
            if g[0] == 'fn':
                exprs(g[4], look)
            elif g[0] == 'decl':
                exprs(g, look)
        for n, fs in self.fns.items():
            if len(fs) != 1 or n == 'main' or n not in calls or any(g[0] == 'proto' and g[2] == n for g in self.u):
                continue
            f = fs[0]
            wr = self.writes(f[4], [p[2] for p in f[3]])
            drop = []
            for i, p in enumerate(f[3]):
                if p[0] or p[3] or wr.get(p[2]):
                    continue
                vals = [self.fold(c[2][i], []) if self.only_const(c[2][i]) else None for c in calls[n]]
                if vals[0] is not None and vecval(vals[0]) and all(v == vals[0] for v in vals):
                    t = norm(vals[0][1]) if vals[0][0] == 'call' else vals[0][2]
                    if t == norm(p[1]):
                        drop.append((i, vals[0]))
            if drop:
                self.changed = True
                f[4][1][:0] = [['decl', False, f[3][i][1], [[f[3][i][2], None, v]]] for i, v in drop]
                gone = {i for i, _ in drop}
                f[3] = [p for i, p in enumerate(f[3]) if i not in gone]
                for c in calls[n]:
                    c[2][:] = [a for i, a in enumerate(c[2]) if i not in gone]

    def only_const(self, e):
        ok = [True]

        def v(x):
            if x[0] == 'id':
                # a local of the same name could hide the constant, so only plain literals and frozen uniforms count
                ok[0] = ok[0] and x[1] in self.const and x[1] not in self.shadow
            elif x[0] not in ('num', 'call', 'un', 'bin', 'mem') or x[0] == 'call' and x[1] in self.fns:
                ok[0] = False
        self.shadow = getattr(self, 'shadow', None) or self.locals()
        walk(e, v)
        return ok[0]

    def locals(self):
        out = {''}

        def decls(s):
            if s[0] == 'decl':
                out.update(d[0] for d in s[3])
            for x in s[1:]:
                if isinstance(x, list) and x:
                    if isinstance(x[0], str) and x[0] in ('block', 'decl', 'if', 'for'):
                        decls(x)
                    elif isinstance(x[0], list) and isinstance(x[0][0], str) and s[0] == 'block':
                        for y in x:
                            decls(y)
        for g in self.u:
            if g[0] == 'fn':
                out.update(p[2] for p in g[3])
                decls(g[4])
        return out

    def dead(self):
        # functions
        used, todo = set(), ['main']
        self.facts()
        while todo:
            n = todo.pop()
            if n in used:
                continue
            used.add(n)
            for f in self.fns.get(n, []):
                exprs(f[4], lambda e: walk(e, lambda x: todo.append(x[1]) if x[0] == 'call' and x[1] in self.fns else None))
        for g in self.u:
            if g[0] == 'decl':
                exprs(g, lambda e: walk(e, lambda x: used.add(x[1]) if x[0] == 'call' else None))
        n = len(self.u)

        def wanted(g):
            if g[2] not in used:
                return False
            s = self.sigs.get(g[2])
            return len(self.fns.get(g[2], [])) < 2 or not s or None in s or tuple(norm(p[1]) for p in g[3]) in s or \
                not any(tuple(norm(p[1]) for p in f[3]) in s for f in self.fns[g[2]])
        self.u[:] = [g for g in self.u if g[0] not in ('fn', 'proto') or wanted(g)]
        self.changed |= len(self.u) != n
        # locals nothing reads
        for f in self.u:
            if f[0] == 'fn':
                f[4] = self.unread(f[4], {p[2] for p in f[3] if p[0]} | set(self.gtype))
        # globals nothing reads
        reads = {}
        for f in self.u:
            if f[0] == 'fn':
                self.reads(f[4], reads)
            elif f[0] == 'decl':
                self.reads(f, reads)
        gone = {n for n in self.gtype if n not in reads and n not in self.protect}
        if gone:
            for f in self.u:
                if f[0] == 'fn':
                    own = {p[2] for p in f[3]}
                    f[4] = self.unwrite(f[4], gone - own - (self.shadowed(f[4]) & gone))
            left = {}
            for f in self.u:
                if f[0] == 'fn':
                    exprs(f[4], lambda e: walk(e, lambda x: left.__setitem__(x[1], 1) if x[0] == 'id' else None))
            for g in self.u:
                if g[0] == 'uni':
                    k = [n for n in g[3] if n.split('[')[0] not in gone]
                    self.changed |= len(k) != len(g[3])
                    g[3] = k
                elif g[0] == 'decl':
                    k = [d for d in g[3] if d[0] not in gone or d[0] in left]
                    self.changed |= len(k) != len(g[3])
                    g[3] = k
            self.u[:] = [g for g in self.u if g[0] != 'decl' or g[3]]

    def shadowed(self, body):
        out = set()

        def go(s):
            if s[0] == 'decl':
                out.update(d[0] for d in s[3])
            elif s[0] == 'block':
                for x in s[1]:
                    go(x)
            elif s[0] == 'if':
                go(s[2])
                if s[3]:
                    go(s[3])
            elif s[0] == 'for':
                go(s[1]), go(s[4])
        go(body)
        return out

    def reads(self, s, out):
        def nested(e, top=False):
            k = e[0]
            write = k in ('as', 'post') or (k == 'un' and e[1] in ('++', '--'))
            if k == 'id' or write and not top:
                n = root(e if k == 'id' else e[2])
                out[n] = out.get(n, 0) + 1
            if write:
                # a write at statement level is no read of its target; index expressions still are reads
                t = e[2]
                while t[0] in ('mem', 'idx'):
                    if t[0] == 'idx':
                        nested(t[2])
                    t = t[1]
                if t[0] != 'id':
                    nested(t)
                if k == 'as':
                    nested(e[3])
            else:
                for x in kids(e):
                    nested(x)

        def go(s):
            k = s[0]
            if k == 'block':
                for x in s[1]:
                    go(x)
            elif k == 'decl':
                for d in s[3]:
                    for e in (d[1], d[2]):
                        if e is not None:
                            nested(e)
            elif k == 'ex':
                nested(s[1], True)
            elif k == 'ret':
                if s[1] is not None:
                    nested(s[1])
            elif k == 'if':
                nested(s[1]), go(s[2])
                if s[3]:
                    go(s[3])
            elif k == 'for':
                go(s[1])
                if s[2] is not None:
                    nested(s[2])
                if s[3] is not None:
                    nested(s[3])
                go(s[4])
        go(s)

    def unread(self, body, keep):
        rd = {}
        self.reads(body, rd)
        gone = self.shadowed(body) - set(rd) - keep
        # a name used both as a global and as a local is left alone
        return self.unwrite(body, gone, True) if gone else body

    def unwrite(self, s, gone, decls=False):
        def pure_target(e):
            while e[0] in ('mem', 'idx'):
                if e[0] == 'idx' and not self.effect_free(e[2]):
                    return False
                e = e[1]
            return True

        def go(s):
            k = s[0]
            if k == 'block':
                out = []
                for x in s[1]:
                    y = go(x)
                    if y is not None:
                        out.append(y)
                return ['block', out]
            if k == 'decl' and decls:
                ds = [d for d in s[3] if d[0] not in gone or (d[2] is not None and not self.effect_free(d[2]))]
                if len(ds) != len(s[3]):
                    self.changed = True
                return ['decl', s[1], s[2], ds] if ds else None
            if k == 'ex':
                e = s[1]
                if e[0] == 'as' and root(e[2]) in gone and pure_target(e[2]):
                    self.changed = True
                    return None if self.effect_free(e[3]) else ['ex', e[3]]
                if (e[0] == 'post' or e[0] == 'un' and e[1] in ('++', '--')) and root(e[2]) in gone:
                    self.changed = True
                    return None
                return s
            if k == 'if':
                return ['if', s[1], go(s[2]) or ['block', []], go(s[3]) if s[3] else None]
            if k == 'for':
                return ['for', s[1], s[2], s[3], go(s[4]) or ['block', []]]
            return s
        return go(s)


def vec(n, v):
    v = [float(x) for x in v]
    if len(set(v)) == 1:
        v = v[:1]
    return ('call', f'vec{n}', [('num', x, 'float') for x in v])


def norm(t):
    if t is None:
        return None
    m = re.fullmatch(r'(float|half)([234])', t)
    if m:
        return 'vec' + m[2]
    m = re.fullmatch(r'(int|bool)([234])', t)
    if m:
        return {'int': 'ivec', 'bool': 'bvec'}[m[1]] + m[2]
    m = re.fullmatch(r'(float|half)([234])x\2', t)
    if m:
        return 'mat' + m[2]
    return 'float' if t == 'half' else t


def value(p, v, t):
    k = p['type']
    if k == 'point':
        return ('call', 'vec2', [('num', float(x), 'float') for x in v])
    if k == 'color':
        h = v.lstrip('#')
        a, h = (h[:2], h[2:]) if len(h) == 8 else ('ff', h)
        return ('call', 'vec4', [('num', int(x, 16) / 255, 'float') for x in (h[:2], h[2:4], h[4:], a)])
    if k == 'switch':
        v = 1.0 if v in (True, 1) else 0.0
    return ('num', int(v), 'int') if t == 'int' else ('num', float(v), 'float')


def slim(sksl, frozen):
    known = set(TYPES)
    try:
        s = Slim(Parser(sksl).unit(), frozen, protect={'image'})
        for _ in range(40):
            s.shadow = None
            if not s.step():
                break
        return put_unit(s.u)
    finally:
        TYPES.intersection_update(known)
