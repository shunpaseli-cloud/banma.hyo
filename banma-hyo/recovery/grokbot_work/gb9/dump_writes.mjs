import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
import fs from 'fs';
const dir='/workspace/banma-hyo/recovery/transcripts/grokbot/';
const files=fs.readdirSync(dir).filter(f=>f.startsWith('helper_'));
for (const f of files){
  const lines=fs.readFileSync(dir+f,'utf8').split('\n');
  lines.forEach((l,idx)=>{
    if(!l.startsWith('{')) return;
    const m=JSON.parse(l);
    const msg=m.message; if(!msg||!Array.isArray(msg.content)) return;
    for(const c of msg.content){
      if(c.type!=='tool_use') continue;
      const code=(c.input&&(c.input.code||c.input.command))||'';
      if(!code) continue;
      const sf=ts.createSourceFile('x.ts',code,ts.ScriptTarget.Latest,true,ts.ScriptKind.TS);
      const hits=[];
      function visit(n){
        if(ts.isCallExpression(n)){
          const t=n.expression.getText(sf);
          if(/writeFile|write_text|open|replace|to_csv|dump|sed/.test(t)) hits.push('CALL '+t+' @'+n.getStart(sf));
        }
        if(ts.isVariableDeclaration(n)) hits.push('VAR '+n.name.getText(sf)+' = '+(n.initializer?n.initializer.getText(sf).slice(0,60).replace(/\n/g,' '):''));
        ts.forEachChild(n,visit);
      }
      visit(sf);
      const shellHeredoc = /<<|cat >|> \S+\.|>\S+\./.test(code);
      if(hits.some(h=>/writeFile|<<|open/.test(h))||shellHeredoc||/writeFile|<<'|> /.test(code)){
        console.log('##',f,idx+1,c.name,'errs',sf.parseDiagnostics.length);
        for(const h of hits) console.log('   ',h);
      }
    }
  });
}
