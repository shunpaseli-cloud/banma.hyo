import fs from 'fs';
import vm from 'vm';
import { transformSync } from '/workspace/banma-hyo/app/frontend/node_modules/esbuild/lib/main.js';
const dir = '../transcripts/grokbot/';
const files = ['helper_graded_fix_54fb9e23.txt','helper_h2_penalty_shadow_66203750.txt','helper_finish_position_e6e20e1c.txt','helper_racecard_2b6cfa56.txt'];
const out = [];
for (const fn of files) {
  const lines = fs.readFileSync(dir+fn,'utf8').split('\n');
  const ctx0 = vm.createContext({ console: { log(){}, error(){} } });
  const ctx = ctx0;
  lines.forEach((line, i) => {
    line = line.trim();
    if (!line.startsWith('{')) return;
    const m = JSON.parse(line);
    const msg = m.message ?? m;
    for (const c of msg.content ?? []) {
      if (c.type !== 'tool_use' || !c.input?.code) continue;
      const writes = [];
      ctx.__wf = async (a) => { writes.push(a); return { path: a.path, bytes: 0 }; };
      ctx.__shell = async () => ({ status:'exited', exitCode: 0, stdout: '', stderr: '' });
      ctx.__read = async () => ({ content: '', totalLines: 0 });
      let code = c.input.code;
      code = code.replace(/\bimport\s*\(/g, 'Promise.resolve({ shell: __shell, writeFile: __wf, read: __read, grep: async () => ({ lines: [] }) }) && ({ shell: __shell, writeFile: __wf, read: __read, grep: async () => ({ lines: [] }) }); ');
      // rewrite imports
      code = code.replace(/import\s*\{([^}]*)\}\s*from\s*["']bot\/box["'];?/g, (all, names) => {
        return names.split(',').map(n => n.trim()).filter(Boolean).map(n => {
          const [orig, alias] = n.split(/\s+as\s+/).map(x => x.trim());
          const local = alias || orig;
          if (orig === 'writeFile') return `const ${local} = __wf;`;
          if (orig === 'shell') return `const ${local} = __shell;`;
          if (orig === 'read') return `const ${local} = __read;`;
          return `const ${local} = async () => ({});`;
        }).join('\n');
      });
      code = code.replace(/import\s*\{[^}]*\}\s*from\s*["'][^"']+["'];?/g, (all) => {
        const names = all.match(/\{([^}]*)\}/)[1];
        return names.split(',').map(n => n.trim()).filter(Boolean).map(n => { const [o,a]=n.split(/\s+as\s+/).map(x=>x.trim()); return `const ${a||o} = async () => '';`; }).join('\n');
      });
      try { code = transformSync(code, { loader: 'ts' }).code; } catch (e) { out.push({ fn, line: i+1, promise: Promise.resolve(), writes, err: 'transform ' + String(e).slice(0,150) }); continue; }
      const p = vm.runInContext('(async () => {\n' + code + '\n})()', ctx, { timeout: 5000 });
      out.push({ fn, line: i+1, promise: p, writes, ctx });
    }
  });
}
for (const o of out) {
  try { await o.promise; } catch (e) { o.err = String(e).slice(0,200); }
}
const summary = [];
for (const o of out) {
  for (const w of o.writes) summary.push({ file: o.fn, line: o.line, path: w.path, len: (w.contents ?? '').length, enc: w.encoding ?? 'utf8' });
  if (o.err) summary.push({ file: o.fn, line: o.line, err: o.err });
}
fs.mkdirSync('extracted', { recursive: true });
let k = 0;
for (const o of out) for (const w of o.writes) {
  k++;
  const safe = String(w.path).replace(/[^A-Za-z0-9_.-]/g, '_');
  fs.writeFileSync(`extracted/${String(k).padStart(2,'0')}__${o.fn.replace('.txt','')}__L${o.line}__${safe}`, w.contents ?? '');
}
console.log(JSON.stringify(summary, null, 1));
