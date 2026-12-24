#!/usr/bin/env python3
"""Rewrites the loops of a shader so that it does not need `#version 300`. The processor renderer of Skia draws nothing for such a shader.

    for (init; test; step) body   becomes   { init; for (int k = 0; k < LIMIT; k++) { if (k > 0) step; if (!(test)) break; body } }

`continue` keeps its meaning because the step stands at the start. Loops that are allowed as they are stay as they are.
"""
import re

LIMIT = 20000
TOK = re.compile(r'/\*.*?\*/|//[^\n]*|[A-Za-z_]\w*|\d*\.?\d+(?:[eE][+-]?\d+)?\w*|\d+\.|\S|\s+', re.S)
NUM = r'-?(?:\d+\.?\d*|\.\d+)'
PLAIN = re.compile(rf'^(?:int|float)\s+(\w+)\s*=\s*{NUM}\s*;\s*\1\s*(?:<|>|<=|>=|==|!=)\s*{NUM}\s*;\s*(?:\1\s*(?:\+\+|--)|(?:\+\+|--)\s*\1|\1\s*[+-]=\s*{NUM})\s*$')


def close(s, i):
    """Index after the bracket that closes the one at i."""
    pair = {'(': ')', '{': '}', '[': ']'}
    a, b, n = s[i], pair[s[i]], 0
    for j in range(i, len(s)):
        n += (s[j] == a) - (s[j] == b)
        if n == 0:
            return j + 1
    raise ValueError('bracket')


def statement(s, i):
    """Index after the statement that starts at i."""
    while s[i].isspace():
        i += 1
    if s[i] == '{':
        return close(s, i)
    m = re.compile(r'(for|while|if)\s*(?=\()').match(s, i)
    if m:
        j = statement(s, close(s, m.end()))
        if m[1] == 'if':
            e = re.compile(r'\s*else\b').match(s, j)
            if e:
                return statement(s, e.end())
        return j
    n = 0
    for j in range(i, len(s)):
        n += (s[j] in '([{') - (s[j] in ')]}')
        if s[j] == ';' and n == 0:
            return j + 1
    raise ValueError('statement')


def rewrite(src):
    src = re.sub(r'/\*.*?\*/|//[^\n]*', ' ', re.sub(r'#version[^\n]*\n', '', src), flags=re.S)
    at, k = 0, 0
    find = re.compile(r'\b(for|while)\s*(?=\()')
    while True:
        m = find.search(src, at)
        if not m:
            return src
        p = m.end()
        q = close(src, p)
        head = src[p + 1:q - 1]
        if m[1] == 'for' and PLAIN.match(head.strip()):
            at = q
            continue
        if re.search(r'\}\s*$', src[:m.start()]) and re.search(r'\bdo\b', src[:m.start()]) and m[1] == 'while':
            raise ValueError('do')
        end = statement(src, q)
        body = src[q:end]
        name = f'es2_{k}'
        k += 1
        if m[1] == 'for':
            init, test, step = head.split(';')
        else:
            init, test, step = '', head, ''
        first = f'if({name}>0){{{step.strip()};}}' if step.strip() else ''
        gate = f'if(!({test.strip()}))break;' if test.strip() else ''
        head = f'{{{init.strip()};' if init.strip() else '{'
        loop = f'{head}for(int {name}=0;{name}<{LIMIT};{name}++){{{first}{gate}'
        src = src[:m.start()] + loop + body + '}}' + src[end:]
        at = m.start() + len(loop)
