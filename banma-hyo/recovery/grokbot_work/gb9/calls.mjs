import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
import fs from 'fs';
const dir='/workspace/banma-hyo/recovery/transcripts/grokbot/';
for (const f of fs.readdirSync(dir).filter(f=>f.startsWith('helper_'))){
  const lines=fs.readFileSync(dir+f,'utf8').split('\n');
  lines.forEach((l,idx)=>{
    if(!l.startsWith('{')) return;
    const m=JSON.parse(l); const msg=m.message; if(!msg||!Array.isArray(msg.content)) return;
    for(const c of msg.content){
      if(c.type!=='tool_use') continue;
      const code=(c.input&&(c.input.code||c.input.command))||'';
      if(!code) continue;
      const sf=ts.createSourceFile('x.ts',code,ts.ScriptTarget.Latest,true,ts.ScriptKind.TS);
      function visit(n){
        if(ts.isCallExpression(n) && n.expression.getText(sf)==='writeFile'){
          const a=n.arguments[0];
          if(a && ts.isObjectLiteralExpression(a)){
            for(const p of a.properties){ console.log(f, idx+1, p.name.getText(sf), '=>', p.initializer.getText(sf).slice(0,120).replace(/\n/g,'\\n')); }
          } else console.log(f, idx+1, 'ARG', a && a.getText(sf).slice(0,100));
        }
        ts.forEachChild(n,visit);
      }
      visit(sf);
    }
  });
}
