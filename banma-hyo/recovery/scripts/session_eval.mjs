// Evaluate all TS cells of one session in order, sharing top-level bindings (like the TS REPL).
import vm from 'vm';
import readline from 'readline';
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';

function hoist(code) {
  const sf = ts.createSourceFile('c.ts', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
  const edits = [];
  for (const st of sf.statements) {
    if (ts.isVariableStatement(st)) {
      const kwStart = st.declarationList.getStart(sf);
      const kwEnd = st.declarationList.declarations.pos;
      edits.push([kwStart, kwEnd, '']);
      for (const d of st.declarationList.declarations) {
        if (!d.initializer) {
          // declare without init: assign undefined
        }
      }
      // prefix assignment: handled by replacing declaration keyword with nothing and adding globalThis? simpler: convert to expression
    }
  }
  return null;
}
function hoistTop(code) {
  const sf = ts.createSourceFile('c.ts', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
  let out = '';
  let last = 0;
  for (const st of sf.statements) {
    if (!ts.isVariableStatement(st)) continue;
    const dl = st.declarationList;
    const exprs = [];
    let ok = true;
    for (const d of dl.declarations) {
      const init = d.initializer ? code.slice(d.initializer.getStart(sf), d.initializer.end) : 'undefined';
      if (ts.isIdentifier(d.name)) {
        exprs.push(`globalThis.${d.name.text} = (${init})`);
      } else if (ts.isObjectBindingPattern(d.name) || ts.isArrayBindingPattern(d.name)) {
        const tmp = `__d${Math.random().toString(36).slice(2, 8)}`;
        const parts = [];
        const walk = (pat, expr) => {
          for (const el of pat.elements) {
            if (ts.isOmittedExpression(el)) continue;
            if (el.dotDotDotToken) { ok = false; return; }
            let sub;
            if (ts.isObjectBindingPattern(pat)) {
              const key = el.propertyName ? el.propertyName.getText(sf) : el.name.getText(sf);
              const k = /^[A-Za-z_$][\w$]*$/.test(key) ? '.' + key : `[${key}]`;
              sub = `${expr}${k}`;
            } else {
              sub = `${expr}[${pat.elements.indexOf(el)}]`;
            }
            if (el.initializer) sub = `(${sub} ?? (${el.initializer.getText(sf)}))`;
            if (ts.isIdentifier(el.name)) parts.push(`globalThis.${el.name.text} = ${sub}`);
            else walk(el.name, sub);
          }
        };
        walk(d.name, tmp);
        exprs.push(`(() => { const ${tmp} = (${init}); ${parts.join('; ')}; })()`);
      } else ok = false;
    }
    if (!ok) continue;
    out += code.slice(last, st.getStart(sf)) + exprs.join('; ') + ';';
    last = st.end;
  }
  out += code.slice(last);
  return out;
}

console.log = () => {}; console.error = () => {}; console.info = () => {};
let captured = [];
const mkProxy = (name) => new Proxy(function(){}, {
  get(t, k) { if (k === 'then') return undefined; if (k === Symbol.toPrimitive) return () => ''; return mkProxy(name + '.' + String(k)); },
  apply() { return Promise.resolve(mkProxy(name + '()')); },
});
async function writeFile(a) { if (a && typeof a === 'object') captured.push({kind:'writeFile', path: typeof a.path === 'string' ? a.path : String(a.path), contents: typeof a.contents === 'string' ? a.contents : null}); return {path: a && a.path, bytes: 0}; }
async function shell(a) { const cmd = typeof a === 'string' ? a : (a && a.command); if (typeof cmd === 'string') captured.push({kind:'shell', command: cmd, cwd: a && a.working_directory}); return {status:'exited', exitCode:0, stdout:'', stderr:''}; }
async function read(a) { return {content:'', totalLines:0}; }
const stubs = { writeFile, shell, read, awaitShell: async()=>'', glob: async()=>({files:[]}), grep: async()=>({lines:[]}) };
const sdk = new Proxy(stubs, {get(t,k){ return k in t ? t[k] : mkProxy(String(k)); }});
const ctx = vm.createContext({ __sdk: sdk, console, setTimeout, clearTimeout, Buffer: undefined, process: {env:{}, argv:[]}, URL, URLSearchParams, TextEncoder, TextDecoder });
for (const [k,v] of Object.entries(stubs)) ctx[k] = v;
const rl = readline.createInterface({input: process.stdin});
for await (const line of rl) {
  if (!line.trim()) continue;
  const job = JSON.parse(line);
  captured = [];
  let code = job.code;
  try { code = ts.transpileModule(code, {compilerOptions:{target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}}).outputText; } catch (e) {}
  const names = new Set();
  code = code.replace(/^\s*import\s*\{([^}]*)\}\s*from\s*["'][^"']+["'];?/gm, (m, inner) => { for (const p of inner.split(',')) { const parts = p.trim().split(/\s+as\s+/); const orig = parts[0].trim(); const n = (parts[1] || parts[0]).trim(); if (n) { names.add(n + '\u0000' + orig); } } return ''; });
  code = code.replace(/^\s*import\s+(\w+)\s+from\s*["'][^"']+["'];?/gm, (m, n) => { names.add(n + '\u0000*' ); return ''; });
  code = code.replace(/^\s*import\s+[^;]+;?$/gm, '');
  code = code.replace(/\bimport\s*\(\s*['"][^'"]+['"]\s*\)/g, 'Promise.resolve(__sdk)');
  let pre = '';
  for (const nn of names) {
    const [n, orig] = nn.split('\u0000');
    if (!/^[A-Za-z_$][\w$]*$/.test(n)) continue;
    pre += `if (typeof ${n} === 'undefined') { var ${n} = ${orig === '*' ? '__sdk' : `(__sdk[${JSON.stringify(orig)}] ?? __sdk)`}; }\n`;
  }
  try { code = hoistTop(code); } catch (e) {}
  let err = null;
  try {
    const src = '(async () => {\n' + pre + code + '\n})()';
    const pr = vm.runInContext(src, ctx, {timeout: 3000});
    let timer;
    await Promise.race([pr, new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('timeout')), 2500); })]);
    clearTimeout(timer);
  } catch (e) { err = String(e && e.message || e).slice(0, 200); }
  process.stdout.write(JSON.stringify({id: job.id, err, captured}) + '\n');
}
process.exit(0);
