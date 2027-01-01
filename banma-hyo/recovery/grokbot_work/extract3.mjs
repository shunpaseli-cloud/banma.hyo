import fs from 'fs';
import vm from 'vm';
import nodeModule from 'module';
import { transformSync } from '/workspace/banma-hyo/app/frontend/node_modules/esbuild/lib/main.js';
const dir = '../transcripts/grokbot/';
const files = ['helper_graded_fix_54fb9e23.txt','helper_h2_penalty_shadow_66203750.txt','helper_finish_position_e6e20e1c.txt','helper_racecard_2b6cfa56.txt'];
const summary = [];
fs.rmSync('extracted', { recursive: true, force: true });
fs.mkdirSync('extracted', { recursive: true });
let k = 0;
for (const fn of files) {
  const lines = fs.readFileSync(dir+fn,'utf8').split('\n');
  const sandbox = { console: { log(){}, error(){}, warn(){} } };
  sandbox.shell = async () => ({ status:'exited', exitCode: 0, stdout: '', stderr: '' });
  sandbox.writeFile = async (a) => { writes.push(a); files_state[a.path] = a.contents; return { path: a.path, bytes: 0 }; };
  sandbox.read = async (a) => ({ content: files_state[a?.path] ?? '', totalLines: 0 });
  sandbox.grep = async () => ({ lines: [] });
  sandbox.checkSubscriptionUsage = async () => 'Weekly usage limit: 1% used.';
  const ctx = vm.createContext(sandbox);
  const files_state = {};
  sandbox.__wf = async (a) => { writes.push(a); files_state[a.path] = a.contents; return { path: a.path, bytes: 0 }; };
  sandbox.__shell = async () => ({ status:'exited', exitCode: 0, stdout: '', stderr: '' });
  sandbox.__read = async (a) => ({ content: files_state[a?.path] ?? '', totalLines: 0 });
  var writes = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line.startsWith('{')) continue;
    const m = JSON.parse(line);
    const msg = m.message ?? m;
    for (const c of msg.content ?? []) {
      if (c.type !== 'tool_use' || !c.input?.code) continue;
      let code = c.input.code;
      const decls = [];
      code = code.replace(/import\s*\{([^}]*)\}\s*from\s*["']([^"']+)["'];?/g, (all, names, mod) => {
        for (let n of names.split(',')) {
          n = n.trim(); if (!n) continue;
          const [orig, alias] = n.split(/\s+as\s+/).map(x => x.trim());
          const local = alias || orig;
          if (mod === 'bot/box' && orig === 'writeFile') decls.push(`var ${local} = __wf;`);
          else if (mod === 'bot/box' && orig === 'shell') decls.push(`var ${local} = __shell;`);
          else if (mod === 'bot/box' && orig === 'read') decls.push(`var ${local} = __read;`);
          else decls.push(`var ${local} = async () => 'Weekly usage limit: 1% used.';`);
        }
        return '';
      });
      code = code.replace(/import\s*\(/g, '__dynimp(');
      sandbox.__dynimp = async () => ({ shell: sandbox.__shell, writeFile: sandbox.__wf, read: sandbox.__read, grep: async () => ({ lines: [] }) });
      let js;
      try { js = transformSync(decls.join('\n') + '\n' + code, { loader: 'ts' }).code; }
      catch (e) { summary.push({ file: fn, line: i+1, err: 'transform ' + String(e).slice(0,120) }); continue; }
      writes = [];
      try {
        const mod = new vm.SourceTextModule(js, { context: ctx });
        await mod.link(async (spec) => {
          const names = [];
          const m = new vm.SyntheticModule(['default'], function () { this.setExport('default', {}); }, { context: ctx });
          return m;
        });
        await mod.evaluate();
      }
      catch (e) { summary.push({ file: fn, line: i+1, err: String(e).slice(0,160) }); }
      for (const w of writes) {
        k++;
        const safe = String(w.path).replace(/[^A-Za-z0-9_.-]/g, '_');
        const name = `extracted/${String(k).padStart(2,'0')}__${fn.replace('.txt','')}__L${i+1}__${safe}`;
        fs.writeFileSync(name, w.contents ?? '');
        summary.push({ file: fn, line: i+1, path: w.path, len: (w.contents ?? '').length, saved: name });
      }
    }
  }
}
fs.writeFileSync('extract_summary.json', JSON.stringify(summary, null, 1));
for (const e of summary) console.log(JSON.stringify(e));
