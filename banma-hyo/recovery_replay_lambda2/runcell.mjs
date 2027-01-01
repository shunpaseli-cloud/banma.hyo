import fs from 'fs'; import path from 'path'; import {execSync} from 'child_process'; import {createRequire} from 'module';
const require=createRequire(import.meta.url); const ts=require('/exec-daemon/node_modules/typescript/lib/typescript.js');
const ROOT='/workspace/banma-hyo/recovery_replay_lambda2'; const MAP=s=>s.split('/home/workdir/').join(ROOT+'/home_workdir/').split('/home/workdir\'').join(ROOT+'/home_workdir\'');
const file=process.argv[2]; let code=fs.readFileSync(file,'utf8');
const box={
 shell: async (i)=>{ const cmd=MAP(i.command); const cwd=i.working_directory?MAP(i.working_directory):ROOT;
   try{ const out=execSync(cmd,{cwd,shell:'/bin/bash',env:{...process.env,PATH:ROOT+'/fakebin:'+process.env.PATH,PYTHONDONTWRITEBYTECODE:'1'},timeout:600000,maxBuffer:1<<28,encoding:'utf8',stdio:['ignore','pipe','pipe']}); return {status:'exited',exitCode:0,stdout:out,stderr:''}; }
   catch(e){ return {status:'exited',exitCode:e.status??1,stdout:String(e.stdout||''),stderr:String(e.stderr||e.message)}; } },
 read: async (i)=>{ const p=MAP(i.path); const t=fs.readFileSync(p,'utf8'); const L=t.split('\n'); const o=(i.offset||1)-1; const lim=i.limit||L.length; return {content:L.slice(o,o+lim).join('\n'),totalLines:L.length}; },
 writeFile: async (i)=>{ const p=MAP(i.path); if(!p.startsWith(ROOT+'/')){ fs.appendFileSync(ROOT+'/logs/writes.log','SKIP-OUTSIDE '+file+' '+p+'\n'); return {path:p,bytes:0}; } fs.mkdirSync(path.dirname(p),{recursive:true}); fs.writeFileSync(p, i.encoding==='base64'?Buffer.from(i.contents,'base64'):MAP(i.contents)); fs.appendFileSync(ROOT+'/logs/writes.log', file+' '+p+'\n'); return {path:p,bytes:0}; },
 glob: async()=>({path:'',files:[],truncated:false}), grep: async()=>({lines:[],truncated:false}), awaitShell: async()=>'' };
const stub=new Proxy({},{get:(t,k)=>box[k]||(async()=>'' )});
globalThis.__stub=stub;
code=code.replace(/import\s*\{([^}]*)\}\s*from\s*["'][^"']+["'];?/g,(m,names)=>'const {'+names.replace(/\bas\b/g,':')+'}=globalThis.__stub;');
code=code.replace(/import\s+\*\s+as\s+(\w+)\s+from\s*["'][^"']+["'];?/g,'const $1=globalThis.__stub;');
const js=ts.transpileModule('(async()=>{\n'+code+'\n})().catch(e=>{console.error("CELLERR",e&&e.message);});',{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText;
const tmp=file+'.replay.mjs'; fs.writeFileSync(tmp,js);
globalThis.cells=[]; 
await import(tmp);
