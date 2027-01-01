import fs from 'fs'; import path from 'path'; import {execSync} from 'child_process'; import {createRequire} from 'module';
const require=createRequire(import.meta.url); const ts=require('/exec-daemon/node_modules/typescript/lib/typescript.js');
const ROOT='/workspace/banma-hyo/recovery_replay_lambda2_run3'; const CALLS='/workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls'; const MAXN=parseInt(process.argv[2]||'430'); const MINN=parseInt(process.argv[3]||'1');
const MAP=s=>s.split('/home/workdir/').join(ROOT+'/home_workdir/').split('/home/workdir\'').join(ROOT+'/home_workdir\'').split('/home/workdir"').join(ROOT+'/home_workdir"').split('/home/workdir`').join(ROOT+'/home_workdir`');
let CUR='';
const log=(f,s)=>fs.appendFileSync(ROOT+'/logs/'+f,s+'\n');
const box={
 shell: async (i)=>{ const cmd=MAP(i.command); const cwd=i.working_directory?MAP(i.working_directory):ROOT; log('shells.log','## '+CUR+'\n'+cmd.slice(0,400));
   try{ const out=execSync(cmd,{cwd,shell:'/bin/bash',env:{...process.env,PATH:ROOT+'/fakebin:'+process.env.PATH,PYTHONDONTWRITEBYTECODE:'1'},timeout:300000,maxBuffer:1<<28,encoding:'utf8',stdio:['ignore','pipe','pipe']}); return {status:'exited',exitCode:0,stdout:out,stderr:''}; }
   catch(e){ return {status:'exited',exitCode:e.status??1,stdout:String(e.stdout||''),stderr:String(e.stderr||e.message)}; } },
 read: async (i)=>{ const p=MAP(i.path); const t=fs.readFileSync(p,'utf8'); const L=t.split('\n'); const o=(i.offset||1)-1; const lim=i.limit||L.length; return {content:L.slice(o,o+lim).join('\n'),totalLines:L.length}; },
 writeFile: async (i)=>{ const p=MAP(i.path); if(!p.startsWith(ROOT+'/')){ log('writes.log','SKIP-OUTSIDE '+CUR+' '+p); return {path:p,bytes:0}; } fs.mkdirSync(path.dirname(p),{recursive:true}); fs.writeFileSync(p, i.encoding==='base64'?Buffer.from(i.contents,'base64'):MAP(i.contents)); log('writes.log',CUR+' '+p); return {path:p,bytes:0}; },
 glob: async()=>({path:'',files:[],truncated:false}), grep: async()=>({lines:[],truncated:false}), awaitShell: async()=>'' , show: async()=>null};
const stub=new Proxy({},{get:(t,k)=>k==='then'?undefined:(box[k]||(async()=>'stub'))});
globalThis.__stub=stub; globalThis.cells=[];
const realST=globalThis.setTimeout; globalThis.setTimeout=(f,d)=>realST(f,Math.min(d||0,20));
function transform(code){
  code=code.replace(/import\(\s*["']bot\/[^"']+["']\s*\)/g,'Promise.resolve(globalThis.__stub)');
  const sf=ts.createSourceFile('c.ts',code,ts.ScriptTarget.ES2022,true,ts.ScriptKind.TS);
  let out=''; let last=0; const post=[];
  const edits=[];
  for(const st of sf.statements){
    if(ts.isImportDeclaration(st)){
      const nb=st.importClause&&st.importClause.namedBindings; let rep='';
      if(nb&&ts.isNamedImports(nb)) rep=nb.elements.map(e=>'globalThis.'+e.name.text+'=globalThis.__stub.'+(e.propertyName?e.propertyName.text:e.name.text)+';').join('');
      else if(nb&&ts.isNamespaceImport(nb)) rep='globalThis.'+nb.name.text+'=globalThis.__stub;';
      edits.push([st.getStart(),st.end,rep]);
    } else if(ts.isVariableStatement(st)){
      // const a=..., {x,y}=... -> var-like global assignment
      const decls=st.declarationList.declarations; let rep='';
      for(const d of decls){
        const init=d.initializer?code.slice(d.initializer.getStart(),d.initializer.end):'undefined';
        if(ts.isIdentifier(d.name)) rep+='globalThis.'+d.name.text+'=('+init+');';
        else { const names=[]; const walk=n=>{ if(ts.isIdentifier(n)) names.push(n.text); else n.forEachChild(walk); }; d.name.elements.forEach(e=>walk(e.name)); rep+='{const '+code.slice(d.name.getStart(),d.name.end)+'=('+init+');'+names.map(n=>'globalThis.'+n+'='+n+';').join('')+'}'; }
      }
      edits.push([st.getStart(),st.end,rep]);
    } else if(ts.isFunctionDeclaration(st)&&st.name){ post.push('globalThis.'+st.name.text+'='+st.name.text+';'); }
  }
  edits.sort((a,b)=>a[0]-b[0]); for(const [s,e,r] of edits){ out+=code.slice(last,s)+r; last=e; } out+=code.slice(last);
  return out+'\n'+post.join('');
}
const files=fs.readdirSync(CALLS).filter(f=>/^\d{5}_(TS|Shell)\.txt$/.test(f)).sort();
for(const f of files){
  const n=parseInt(f.slice(0,5)); if(n>MAXN||n<MINN) continue; CUR=f;
  let code=fs.readFileSync(CALLS+'/'+f,'utf8'); log('replay.log','== '+f+' '+new Date().toISOString());
  if(f.includes('_Shell')){ await box.shell({command:code}); continue; }
  let js;
  try{ js=ts.transpile('(async()=>{\n'+transform(code)+'\n})()',{target:ts.ScriptTarget.ES2022}); }catch(e){ log('replay.log','TRANSFORMERR '+e.message); continue; }
  try{ const p=(0,eval)(js); await Promise.race([p,new Promise(r=>realST(()=>r('TIMEOUT'),20000))]).then(v=>{ if(v==='TIMEOUT') log('replay.log','TIMEOUT '+f); }); }
  catch(e){ log('replay.log','CELLERR '+f+' '+String(e&&e.message).slice(0,200)); }
}
log('replay.log','REPLAYDONE'); process.exit(0);
