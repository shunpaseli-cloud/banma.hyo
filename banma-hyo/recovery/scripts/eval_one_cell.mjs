import fs from 'fs';
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
const [file, lineNo, outdir] = process.argv.slice(2);
const raw = fs.readFileSync(file,"utf8"); let line; try { line = JSON.parse(raw.split("\n")[Number(lineNo)-1]); } catch { line = {message:{content:[{type:"tool_use", input:{code: raw}}]}}; }
const o = line;
let code = '';
for (const c of o.message.content) if (c.type==='tool_use') code += (c.input.code||'') + '\n';
const aliases = [...code.matchAll(/import\s*\{([^}]*)\}\s*from\s*['"]bot\/box['"]/g)].flatMap(m=>m[1].split(',').map(x=>x.trim()).filter(Boolean));
code = code.replace(/^\s*import\s[^;]*?from\s+['"][^'"]+['"];?/gm, '');
const js = ts.transpileModule(code, {compilerOptions:{target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}}).outputText;
const caps = [];
const writeFile = async (a) => { caps.push(a); return {path:a.path, bytes:0}; };
const shell = async (a) => ({status:'exited', exitCode:0, stdout:'', stderr:''});
const read = async () => ({content:'', totalLines:0});
const checkSubscriptionUsage = async () => ({});
const names=['writeFile','shell','read','console','checkSubscriptionUsage']; const vals=[writeFile,shell,read,{log(){},error(){}},checkSubscriptionUsage];
for (const a of aliases){ const [orig, alias] = a.split(/\s+as\s+/).map(x=>x.trim()); if (alias){ names.push(alias); vals.push(orig==='writeFile'?writeFile:orig==='shell'?shell:read);} }
const fn = new (Object.getPrototypeOf(async function(){}).constructor)(...names, js);
await fn(...vals);
fs.mkdirSync(outdir,{recursive:true});
caps.forEach((a,i)=>{ if (typeof a.contents==='string'){ const p=`${outdir}/cell_${lineNo}_${i}.txt`; fs.writeFileSync(p,a.contents); console.log(i,a.path,a.contents.length,p);} else console.log(i,a.path,'NULL'); });
