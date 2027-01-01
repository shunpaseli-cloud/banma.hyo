// Replay recorded TS cells of one session with a virtual filesystem seeded from JSON (stdin first line: {"seed": {...}}).
import vm from 'vm';
import readline from 'readline';
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
console.log = () => {}; console.error = () => {}; console.info = () => {};
let captured = [];
const FS = new Map();
const mkProxy = (name) => new Proxy(function(){}, {
  get(t, k) { if (k === 'then') return undefined; if (k === Symbol.toPrimitive) return () => ''; return mkProxy(name + '.' + String(k)); },
  apply() { return Promise.resolve(mkProxy(name + '()')); },
});
async function writeFile(a) {
  if (a && typeof a === 'object' && typeof a.path === 'string') {
    let c = a.contents;
    if (typeof c !== 'string' && c && typeof c.toBase64 !== 'function' && a.encoding === 'base64') c = null;
    captured.push({kind:'writeFile', path: a.path, contents: typeof c === 'string' ? c : null});
    if (typeof c === 'string') FS.set(a.path, c);
  }
  return {path: a && a.path, bytes: 0};
}
async function read(a) { const p = a && a.path; const c = FS.has(p) ? FS.get(p) : ''; return {content: c, totalLines: c.split('\n').length}; }
async function shell(a) { const cmd = typeof a === 'string' ? a : (a && a.command); if (typeof cmd === 'string') captured.push({kind:'shell', command: cmd, cwd: a && a.working_directory}); return {status:'exited', exitCode:0, stdout:'', stderr:''}; }
const stubs = { writeFile, shell, read, awaitShell: async()=>'', glob: async()=>({files:[]}), grep: async()=>({lines:[]}) };
const sdk = new Proxy(stubs, {get(t,k){ return k in t ? t[k] : mkProxy(String(k)); }});
const ctx = vm.createContext({ __sdk: sdk, console, setTimeout, clearTimeout, URL, URLSearchParams, TextEncoder, TextDecoder });
for (const [k,v] of Object.entries(stubs)) ctx[k] = v;

function hoistTop(code) {
  const sf = ts.createSourceFile('c.ts', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
  let out = ''; let last = 0;
  for (const st of sf.statements) {
    if (!ts.isVariableStatement(st)) continue;
    const dl = st.declarationList; const exprs = []; let ok = true;
    for (const d of dl.declarations) {
      const init = d.initializer ? code.slice(d.initializer.getStart(sf), d.initializer.end) : 'undefined';
      if (ts.isIdentifier(d.name)) exprs.push(`globalThis.${d.name.text} = (${init})`);
      else if (ts.isObjectBindingPattern(d.name) || ts.isArrayBindingPattern(d.name)) {
        const tmp = `__d${Math.random().toString(36).slice(2, 8)}`; const parts = [];
        const walk = (pat, expr) => {
          for (const el of pat.elements) {
            if (ts.isOmittedExpression(el)) continue;
            if (el.dotDotDotToken) { ok = false; return; }
            let sub;
            if (ts.isObjectBindingPattern(pat)) {
              const key = el.propertyName ? el.propertyName.getText(sf) : el.name.getText(sf);
              const k = /^[A-Za-z_$][\w$]*$/.test(key) ? '.' + key : `[${key}]`;
              sub = `${expr}${k}`;
            } else sub = `${expr}[${pat.elements.indexOf(el)}]`;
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

const rl = readline.createInterface({input: process.stdin});
let first = true;
for await (const line of rl) {
  if (!line.trim()) continue;
  const job = JSON.parse(line);
  if (first && job.seed) { for (const [k,v] of Object.entries(job.seed)) FS.set(k, v); first = false; continue; }
  first = false;
  captured = [];
  let code = job.code;
  try { code = ts.transpileModule(code, {compilerOptions:{target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}}).outputText; } catch (e) {}
  const names = new Set();
  code = code.replace(/^\s*import\s*\{([^}]*)\}\s*from\s*["'][^"']+["'];?/gm, (m, inner) => { for (const p of inner.split(',')) { const parts = p.trim().split(/\s+as\s+/); names.add((parts[1] || parts[0]).trim() + '\u0000' + parts[0].trim()); } return ''; });
  code = code.replace(/^\s*import\s+(\w+)\s+from\s*["'][^"']+["'];?/gm, (m, n) => { names.add(n + '\u0000*'); return ''; });
  code = code.replace(/^\s*import\s+[^;\n]*\s+from\s*['"][^'"]+['"];?$/gm, '');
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
process.stdout.write(JSON.stringify({fs: Object.fromEntries(FS)}) + '\n');
process.exit(0);
