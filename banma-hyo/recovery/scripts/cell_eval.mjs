// Evaluate recorded TS cells with stubbed SDK; capture writeFile calls and shell commands.
import fs from 'fs';
import readline from 'readline';
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
const captured = [];
let cur = null;
const mkProxy = (name) => new Proxy(function(){}, {
  get(t, k) { if (k === 'then') return undefined; if (k === Symbol.toPrimitive) return () => ''; return mkProxy(name + '.' + String(k)); },
  apply() { return Promise.resolve(mkProxy(name + '()')); },
});
async function writeFile(a) { if (a && typeof a === 'object') captured.push({kind:'writeFile', path: a.path, contents: typeof a.contents === 'string' ? a.contents : null, enc: a.encoding || null}); return {path: a && a.path, bytes: 0}; }
async function shell(a) { const cmd = typeof a === 'string' ? a : (a && a.command); if (typeof cmd === 'string') captured.push({kind:'shell', command: cmd, cwd: a && a.working_directory}); return {status:'exited', exitCode:0, stdout:'', stderr:''}; }
async function read(a) { return {content:'', totalLines:0}; }
const stubs = { writeFile, shell, read, awaitShell: async()=>'', glob: async()=>({files:[]}), grep: async()=>({lines:[]}) };
console.log = () => {}; console.error = () => {}; console.info = () => {};
const rl = readline.createInterface({input: process.stdin});
const jobs = [];
for await (const line of rl) { if (line.trim()) jobs.push(JSON.parse(line)); }
for (const job of jobs) {
  captured.length = 0;
  let code = job.code;
  const names = new Set();
  code = code.replace(/^\s*import\s*\{([^}]*)\}\s*from\s*["'][^"']+["'];?/gm, (m, inner) => { for (const p of inner.split(',')) { const n = p.trim().split(/\s+as\s+/).pop(); if (n) names.add(n.trim()); } return ''; });
  code = code.replace(/^\s*import\s+[^;]+;?$/gm, '');
  code = code.replace(/\bimport\s*\(\s*['"][^'"]+['"]\s*\)/g, 'Promise.resolve(__sdk)');
  const args = ['__sdk']; const vals = [new Proxy(stubs, {get(t,k){ return k in t ? t[k] : mkProxy(String(k)); }})];
  for (const n of names) { if (!/^[A-Za-z_$][\w$]*$/.test(n)) continue; args.push(n); vals.push(stubs[n] || mkProxy(n)); }
  let err = null;
  try {
    const f = new AsyncFunction(...args, code);
    let timer;
    await Promise.race([f(...vals), new Promise((_, rej) => { timer = setTimeout(() => rej(new Error('timeout')), 1500); })]);
    clearTimeout(timer);
  } catch (e) { err = String(e && e.message || e).slice(0, 200); }
  process.stdout.write(JSON.stringify({id: job.id, err, captured}) + '\n');
}
process.exit(0);
