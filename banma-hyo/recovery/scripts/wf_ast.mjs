import fs from 'fs';
import ts from '/exec-daemon/node_modules/typescript/lib/typescript.js';
const [file, lineNo, outdir] = process.argv.slice(2);
const o = JSON.parse(fs.readFileSync(file,'utf8').split('\n')[Number(lineNo)-1]);
let code='';
for (const c of o.message.content) if (c.type==='tool_use') code += (c.input.code||'')+'\n';
const sf = ts.createSourceFile('c.ts', code, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TS);
const decls = {};
function walkd(n){ if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.initializer) decls[n.name.text]=n.initializer; ts.forEachChild(n, walkd); }
walkd(sf);
const calls=[];
function walk(n){ if (ts.isCallExpression(n) && /writeFile$/.test(n.expression.getText(sf)) && n.arguments[0] && ts.isObjectLiteralExpression(n.arguments[0])) calls.push(n.arguments[0]); ts.forEachChild(n, walk); }
walk(sf);
fs.mkdirSync(outdir,{recursive:true});
let i=0;
for (const obj of calls) {
  let p=null,c=null;
  for (const pr of obj.properties) if (ts.isPropertyAssignment(pr)) { if (pr.name.getText(sf)==='path') p=pr.initializer.getText(sf); if (pr.name.getText(sf)==='contents') c=pr.initializer; }
  if (!c) continue;
  let expr = c.getText(sf);
  if (ts.isIdentifier(c) && decls[c.text]) expr = decls[c.text].getText(sf);
  try { const v = eval(expr); if (typeof v==='string') { const out=`${outdir}/w_${lineNo}_${i}.txt`; fs.writeFileSync(out, v); console.log(i, p, v.length, out);} else console.log(i,p,'notstring'); }
  catch(e){ console.log(i, p, 'fail', e.message); }
  i++;
}
