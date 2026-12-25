// Rewrites an Alight Motion style animate(env, el, p) script so AureaScript runs it:
// no regular expressions, no function wide `var`, no undeclared names, characters above
// U+FFFF as single characters. usage: node aureascript.mjs < {"id": source} > {"id": {code, issues, regex}}
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
const acorn = createRequire(process.env.ACORN_DIR ? process.env.ACORN_DIR + '/' : import.meta.url)('acorn');

const isFn = (n) => /^(FunctionDeclaration|FunctionExpression|ArrowFunctionExpression)$/.test(n.type);
const names = (p) => p.type === 'Identifier' ? [p.name] : p.type === 'AssignmentPattern' ? names(p.left) : p.type === 'RestElement' ? names(p.argument)
  : p.type === 'ArrayPattern' ? p.elements.filter(Boolean).flatMap(names) : p.type === 'ObjectPattern' ? p.properties.flatMap((q) => names(q.value || q.argument)) : [];
const STR = { replace: '__replace', split: '__split', match: '__match', test: '__test', exec: '__exec', search: '__search' };

export function convert(src) {
  src = src.replace(/\/iu;/g, '/i;').replace(/\/giu\)/g, '/gi)');
  const ast = acorn.parse(src, { ecmaVersion: 2022 });
  const edits = [], issues = [], regex = [], hoist = new Map(), known = new Set(), assigned = new Set();
  const put = (a, b, t) => edits.push([a, b, t]);
  const walk = (n, fn, parent, key) => {
    if (!n || typeof n.type !== 'string') return;
    let scope = fn;
    if (isFn(n)) {
      n.params.flatMap(names).forEach((x) => known.add(x));
      if (n.id) known.add(n.id.name);
      scope = n;
    }
    if (n.type === 'VariableDeclaration') {
      n.declarations.flatMap((d) => names(d.id)).forEach((x) => known.add(x));
      if (n.kind === 'var') {
        const own = new Set(isFn(fn) ? fn.params.flatMap(names) : []);
        const list = hoist.get(fn) || new Set();
        n.declarations.flatMap((d) => names(d.id)).forEach((x) => own.has(x) || list.add(x));
        hoist.set(fn, list);
        const loop = parent && /^For(In|Of)Statement$/.test(parent.type) && key === 'left';
        if (loop) put(n.start, n.declarations[0].id.start, '');
        else if (parent && parent.type === 'ForStatement' && key === 'init') {
          const live = n.declarations.filter((d) => d.init);
          if (live.length > 1) put(parent.start, parent.start, live.slice(0, -1).map((d) => `${out(d.id)}=${out(d.init)};`).join('')), put(n.start, live.at(-1).start, '');
          else if (live.length) put(n.start, live[0].start, '');
          else put(n.start, n.end, '');
        } else {
          let at = n.start;
          for (const d of n.declarations) {
            put(at, d.init ? d.start : d.end, at === n.start ? '' : ';');
            at = d.end;
          }
        }
      }
    }
    if (n.type === 'AssignmentExpression') names(n.left).forEach((x) => assigned.add(x));
    if (n.type === 'Literal' && typeof n.value === 'number' && !/^\d+(\.\d+)?$/.test(n.raw)) put(n.start, n.end, String(n.value));
    if (/^(ExpressionStatement|VariableDeclaration|ReturnStatement|BreakStatement|ContinueStatement|ThrowStatement|DoWhileStatement)$/.test(n.type)
      && src[n.end - 1] !== ';' && !(parent && /^For/.test(parent.type) && key !== 'body')) put(n.end, n.end, ';');
    if (n.type === 'Literal' && n.regex) {
      regex.push(n.raw);
      put(n.start, n.end, `__rx(${JSON.stringify(n.regex.pattern)},${JSON.stringify(n.regex.flags)})`);
    }
    if (n.type === 'CallExpression' && n.callee.type === 'MemberExpression' && !n.callee.computed) {
      const m = n.callee.property.name, o = n.callee.object;
      if (Object.hasOwn(STR, m)) {
        put(n.start, n.start, STR[m] + '(');
        put(src.lastIndexOf('.', n.callee.property.start), n.arguments.length ? n.arguments[0].start : n.end - 1, n.arguments.length ? ',' : '');
      } else if (o.type === 'Identifier' && o.name === 'String' && /^from(CharCode|CodePoint)$/.test(m)) put(n.callee.start, n.callee.end, '__chars');
      else if (o.type === 'Identifier' && o.name === 'Number' && /^parse/.test(m)) put(o.start, n.callee.property.start, '');
      else if (/^(normalize|matchAll|toLocaleString|toLocaleUpperCase|toLocaleLowerCase)$/.test(m)) issues.push('method ' + m);
    }
    if (n.type === 'SequenceExpression' && !(parent.type === 'ForStatement' && key === 'update')) issues.push('comma operator');
    if (/^(LabeledStatement|WithStatement|ClassDeclaration|ClassExpression|TaggedTemplateExpression|DebuggerStatement)$/.test(n.type)) issues.push(n.type);
    if (n.type === 'Property' && n.kind !== 'init') issues.push('getter');
    if (n.type === 'NewExpression' && n.callee.name === 'RegExp') issues.push('new RegExp');
    for (const k of Object.keys(n)) {
      if (k === 'type' || k === 'regex') continue;
      const v = n[k];
      if (Array.isArray(v)) v.forEach((c) => walk(c, scope, n, k));
      else if (v && typeof v.type === 'string') walk(v, scope, n, k);
    }
  };
  const out = (n) => src.slice(n.start, n.end);
  walk(ast, ast, null, null);
  for (const [fn, set] of hoist) {
    if (!set.size) continue;
    const at = fn === ast ? 0 : fn.body.start + 1;
    put(at, at, `let ${[...set].join(',')};`);
  }
  const loose = [...assigned].filter((x) => !known.has(x));
  if (loose.length) put(0, 0, `let ${loose.join(',')};`);
  edits.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  let code = '', at = 0;
  for (const [a, b, t] of edits) {
    if (a < at) { issues.push('overlapping edit'); continue; }
    code += src.slice(at, a) + t;
    at = b;
  }
  return { code: code + src.slice(at), issues: [...new Set(issues)], regex };
}

if (process.argv[1] && import.meta.url.endsWith(process.argv[1].split('/').pop())) {
  const all = JSON.parse(readFileSync(0, 'utf8')), res = {};
  for (const [k, s] of Object.entries(all)) {
    try { res[k] = convert(s); } catch (e) { res[k] = { code: null, issues: ['parse: ' + e.message], regex: [] }; }
  }
  process.stdout.write(JSON.stringify(res));
}
