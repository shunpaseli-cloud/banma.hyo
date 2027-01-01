// GB-9 extractor: statically evaluate TS cells of helper transcripts, track string variables across cells,
// capture writeFile writes, apply later edits (replace / slice) in order.
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
import fs from 'fs';
const dir='/workspace/banma-hyo/recovery/transcripts/grokbot/';
const UNK = Symbol('unknown');
const out = {};
function loadCells(f){
  const lines=fs.readFileSync(dir+f,'utf8').split('\n'); const cells=[];
  lines.forEach((l,idx)=>{ if(!l.startsWith('{')) return; const m=JSON.parse(l); const msg=m.message; if(!msg||!Array.isArray(msg.content)) return;
    for(const c of msg.content){ if(c.type==='tool_use'){ const code=(c.input&&(c.input.code||c.input.command))||''; cells.push({line:idx+1,name:c.name,code}); } } });
  return cells;
}
function ev(n, sf, env, log){
  if(!n) return UNK;
  if(ts.isStringLiteral(n)||ts.isNoSubstitutionTemplateLiteral(n)) return n.text;
  if(ts.isNumericLiteral(n)) return Number(n.text);
  if(ts.isParenthesizedExpression(n)) return ev(n.expression,sf,env,log);
  if(ts.isTemplateExpression(n)){
    let s=n.head.text;
    for(const sp of n.templateSpans){ const v=ev(sp.expression,sf,env,log); if(v===UNK) return UNK; s+=String(v)+sp.literal.text; }
    return s;
  }
  if(ts.isTaggedTemplateExpression(n)){
    if(n.tag.getText(sf)==='String.raw'){
      const t=n.template;
      if(ts.isNoSubstitutionTemplateLiteral(t)) return t.rawText ?? t.text;
      let s=t.head.rawText ?? t.head.text;
      for(const sp of t.templateSpans){ const v=ev(sp.expression,sf,env,log); if(v===UNK) return UNK; s+=String(v)+(sp.literal.rawText ?? sp.literal.text); }
      return s;
    }
    return UNK;
  }
  if(ts.isIdentifier(n)){ return env.has(n.text)? env.get(n.text) : UNK; }
  if(ts.isBinaryExpression(n) && n.operatorToken.kind===ts.SyntaxKind.PlusToken){
    const a=ev(n.left,sf,env,log), b=ev(n.right,sf,env,log); if(a===UNK||b===UNK) return UNK; return (typeof a==='number'&&typeof b==='number')? a+b : String(a)+String(b);
  }
  if(ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)){
    const meth=n.expression.name.text; const recv=ev(n.expression.expression,sf,env,log);
    if(typeof recv!=='string') return UNK;
    const args=n.arguments.map(a=>ev(a,sf,env,log));
    if(args.some(a=>a===UNK)) return UNK;
    if(meth==='replace'){ const [a,b]=args; if(typeof a!=='string') return UNK; if(!recv.includes(a)) { log.push('replace: pattern not found: '+a.slice(0,80)); return UNK; } return recv.replace(a,b); }
    if(meth==='replaceAll'){ const [a,b]=args; return recv.split(a).join(b); }
    if(meth==='indexOf') return recv.indexOf(args[0]);
    if(meth==='slice') return recv.slice(...args);
    if(meth==='trim') return recv.trim();
    return UNK;
  }
  if(ts.isAwaitExpression(n)) return UNK; // reads from disk handled separately
  return UNK;
}
for (const f of fs.readdirSync(dir).filter(f=>f.startsWith('helper_'))){
  const env=new Map(); const files={}; const events=[]; const log=[];
  for(const cell of loadCells(f)){
    if(cell.name!=='TS' || !cell.code) continue;
    const sf=ts.createSourceFile('x.ts',cell.code,ts.ScriptTarget.Latest,true,ts.ScriptKind.TS);
    // walk statements in source order
    const nodes=[];
    (function collect(n){ if(ts.isVariableDeclaration(n)||ts.isBinaryExpression(n)&&n.operatorToken.kind===ts.SyntaxKind.EqualsToken||ts.isCallExpression(n)) nodes.push(n); ts.forEachChild(n,collect); })(sf);
    nodes.sort((a,b)=>a.getStart(sf)-b.getStart(sf));
    for(const n of nodes){
      if(ts.isVariableDeclaration(n) && ts.isIdentifier(n.name)){
        const init=n.initializer;
        // detect read of a file: (await read({path:X,...})).content
        const txt=init?init.getText(sf):'';
        const rm=txt.match(/read\(\{path:\s*([^,}]+)/);
        if(rm && /\.content/.test(txt)){
          const pe=ts.createSourceFile('p.ts','('+rm[1]+')',ts.ScriptTarget.Latest,true).statements[0].expression;
          // evaluate path with same env: reuse by parsing
          const p = evPathText(rm[1], env);
          if(p && files[p]){ env.set(n.name.text, files[p].content); events.push({line:cell.line,kind:'read',var:n.name.text,path:p}); }
          else { env.set(n.name.text, UNK); events.push({line:cell.line,kind:'read-untracked',var:n.name.text,path:p}); }
          continue;
        }
        env.set(n.name.text, ev(init,sf,env,log));
      } else if(ts.isBinaryExpression(n) && ts.isIdentifier(n.left)){
        env.set(n.left.text, ev(n.right,sf,env,log));
      } else if(ts.isCallExpression(n) && n.expression.getText(sf)==='writeFile'){
        const a=n.arguments[0]; let p=UNK, c=UNK;
        if(a && ts.isObjectLiteralExpression(a)) for(const pr of a.properties){ const nm=pr.name.getText(sf); if(nm==='path') p=ev(pr.initializer,sf,env,log); if(nm==='contents') c=ev(pr.initializer,sf,env,log); }
        events.push({line:cell.line,kind:'writeFile',path:p===UNK?null:p,known:c!==UNK,len:c===UNK?null:c.length});
        if(p!==UNK){ if(c!==UNK) files[p]={content:c,history:[...(files[p]?.history||[]),{line:cell.line,op:'writeFile'}]}; else files[p]={content:null,history:[...(files[p]?.history||[]),{line:cell.line,op:'writeFile-unknown'}]}; }
      }
    }
  }
  out[f]={events, files:Object.fromEntries(Object.entries(files).map(([k,v])=>[k,{len:v.content===null?null:v.content.length,history:v.history}])), log};
  fs.mkdirSync('stage',{recursive:true});
  for(const [k,v] of Object.entries(files)){ if(v.content===null) continue; const fn='stage/'+f.replace('.txt','')+'__'+k.replace(/\//g,'_'); fs.writeFileSync(fn,v.content); }
}
function evPathText(t, env){
  t=t.trim();
  if(/^"[^"]*"$/.test(t)||/^'[^']*'$/.test(t)) return t.slice(1,-1);
  let m=t.match(/^(\w+)\s*\+\s*["']([^"']*)["']$/); if(m && typeof env.get(m[1])==='string') return env.get(m[1])+m[2];
  if(/^\w+$/.test(t) && typeof env.get(t)==='string') return env.get(t);
  m=t.match(/^`\$\{(\w+)\}([^`]*)`$/); if(m && typeof env.get(m[1])==='string') return env.get(m[1])+m[2];
  return null;
}
fs.writeFileSync('extract_events.json', JSON.stringify(out,null,1));
for(const [f,o] of Object.entries(out)){ console.log('#####',f); for(const e of o.events) console.log(' ',JSON.stringify(e)); for(const [k,v] of Object.entries(o.files)) console.log('  FILE',k,v.len,JSON.stringify(v.history)); if(o.log.length) console.log('  LOG',o.log); }
